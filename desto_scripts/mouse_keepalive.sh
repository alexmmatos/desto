#!/usr/bin/env bash

# ==========================================
# MOUSE KEEP ALIVE
# Ubuntu + Wayland + ydotool
# ==========================================

# Configurações
INTERVALO_MIN=5
INTERVALO_MAX=15

DISTANCIA_MIN=2
DISTANCIA_MAX=5

# Tempo entre ida e retorno
TEMPO_MOVIMENTO=0.3

# ==========================================
# INICIALIZAÇÃO
# ==========================================

clear

echo "=========================================="
echo "             MOUSE KEEP ALIVE"
echo "=========================================="
echo
echo "Status: ATIVO"
echo "Intervalo: ${INTERVALO_MIN}-${INTERVALO_MAX} segundos"
echo "Distância: ${DISTANCIA_MIN}-${DISTANCIA_MAX} pixels"
echo
echo "Pressione CTRL+C para encerrar."
echo "=========================================="

# ==========================================
# ENCERRAMENTO SEGURO
# ==========================================

cleanup() {
    echo
    echo "Encerrando Mouse Keep Alive..."
    exit 0
}

trap cleanup INT TERM

# ==========================================
# VERIFICAÇÕES
# ==========================================

if ! command -v ydotool >/dev/null 2>&1; then
    echo "ERRO: ydotool não está instalado."
    exit 1
fi

if [[ ! -e /dev/uinput ]]; then
    echo "ERRO: dispositivo /dev/uinput não encontrado."
    echo "Execute: sudo modprobe uinput"
    exit 1
fi

# ==========================================
# FUNÇÕES
# ==========================================

numero_aleatorio() {
    local minimo=$1
    local maximo=$2

    echo $((RANDOM % (maximo - minimo + 1) + minimo))
}

# movimentar_mouse() {

#     # Distâncias aleatórias
#     DISTANCIA_X=$(numero_aleatorio "$DISTANCIA_MIN" "$DISTANCIA_MAX")
#     DISTANCIA_Y=$(numero_aleatorio "$DISTANCIA_MIN" "$DISTANCIA_MAX")

#     # Direções aleatórias
#     if (( RANDOM % 2 )); then
#         DX=$DISTANCIA_X
#     else
#         DX=$((-DISTANCIA_X))
#     fi

#     if (( RANDOM % 2 )); then
#         DY=$DISTANCIA_Y
#     else
#         DY=$((-DISTANCIA_Y))
#     fi

#     # Move o mouse
#     if ! ydotool mousemove -- "$DX" "$DY"; then
#         echo "ERRO: não foi possível movimentar o mouse."
#         exit 1
#     fi

#     sleep "$TEMPO_MOVIMENTO"

#     # Retorna à posição anterior
#     if ! ydotool mousemove -- "$((-DX))" "$((-DY))"; then
#         echo "ERRO: não foi possível retornar o mouse."
#         exit 1
#     fi
# }
movimentar_mouse() {

    # Captura a posição atual do cursor
    POSICAO=$(xdotool getmouselocation --shell)

    eval "$POSICAO"

    # Guarda as coordenadas originais
    X_ORIGINAL=$X
    Y_ORIGINAL=$Y

    # Distâncias aleatórias
    DISTANCIA_X=$(numero_aleatorio "$DISTANCIA_MIN" "$DISTANCIA_MAX")
    DISTANCIA_Y=$(numero_aleatorio "$DISTANCIA_MIN" "$DISTANCIA_MAX")

    # Direções aleatórias
    if (( RANDOM % 2 )); then
        DX=$DISTANCIA_X
    else
        DX=$((-DISTANCIA_X))
    fi

    if (( RANDOM % 2 )); then
        DY=$DISTANCIA_Y
    else
        DY=$((-DISTANCIA_Y))
    fi

    # Calcula a nova posição
    NOVO_X=$((X_ORIGINAL + DX))
    NOVO_Y=$((Y_ORIGINAL + DY))

    # Move para a nova posição
    if ! ydotool mousemove "$NOVO_X" "$NOVO_Y"; then
        echo "ERRO: não foi possível movimentar o mouse."
        exit 1
    fi

    sleep "$TEMPO_MOVIMENTO"

    # Retorna exatamente à posição original
    if ! ydotool mousemove "$X_ORIGINAL" "$Y_ORIGINAL"; then
        echo "ERRO: não foi possível retornar o mouse."
        exit 1
    fi
}

# ==========================================
# LOOP PRINCIPAL
# ==========================================

while true; do

    movimentar_mouse

    INTERVALO=$(numero_aleatorio "$INTERVALO_MIN" "$INTERVALO_MAX")

    echo "[$(date '+%H:%M:%S')] Movimento: X=${DX}, Y=${DY} | Próximo em ${INTERVALO}s"

    sleep "$INTERVALO"

done