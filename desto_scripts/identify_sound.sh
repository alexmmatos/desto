#!/usr/bin/env bash

# ==========================================
# AUDIO DETECTOR
# Ubuntu + Wayland + PipeWire/PulseAudio
# ==========================================

LIMITE_DB="-45dB"
DURACAO_SILENCIO="0.25"

# Verificações
for CMD in pactl ffmpeg jq; do
    if ! command -v "$CMD" >/dev/null 2>&1; then
        echo "ERRO: $CMD não está instalado."
        exit 1
    fi
done

# Identifica a saída de áudio padrão
SINK=$(pactl get-default-sink)

if [[ -z "$SINK" ]]; then
    echo "ERRO: não foi possível identificar a saída de áudio."
    exit 1
fi

MONITOR="${SINK}.monitor"

echo "=========================================="
echo "             AUDIO DETECTOR"
echo "=========================================="
echo "Saída: $SINK"
echo "Monitor: $MONITOR"
echo "Limite: $LIMITE_DB"
echo
echo "Monitoramento ATIVO"
echo "Pressione CTRL+C para encerrar."
echo "=========================================="

# Identifica aplicativos com áudio ativo
identificar_programas() {
    pactl -f json list sink-inputs 2>/dev/null |
        jq -r '
            .[] |
            .properties["application.name"] //
            .properties["application.process.binary"] //
            "Aplicativo desconhecido"
        ' | sort -u
}

# Captura áudio e detecta quando o silêncio termina
ffmpeg \
    -hide_banner \
    -nostats \
    -loglevel info \
    -f pulse \
    -i "$MONITOR" \
    -af "silencedetect=noise=${LIMITE_DB}:d=${DURACAO_SILENCIO}" \
    -f null - 2>&1 |
while IFS= read -r linha; do

    if [[ "$linha" == *"silence_end:"* ]]; then

        echo
        echo "[$(date '+%H:%M:%S')] SOM DETECTADO!"

        echo "Aplicativos com reprodução ativa:"

        PROGRAMAS=$(identificar_programas)

        if [[ -n "$PROGRAMAS" ]]; then
            echo "$PROGRAMAS"
        else
            echo "Nenhum aplicativo identificado."
        fi

        echo "------------------------------------------"
    fi

done