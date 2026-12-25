import subprocess
import time
import random
import signal

running = True

def shutdown(sig, frame):
    global running
    running = False
    print("\nEncerrando Mouse Keep Alive...")

signal.signal(signal.SIGINT, shutdown)
signal.signal(signal.SIGTERM, shutdown)

print("Mouse Keep Alive iniciado no Wayland!")

while running:
    try:
        # Pequeno movimento relativo do mouse
        dx = random.choice([-2, 2])
        dy = random.choice([-2, 2])

        subprocess.run(
            ["ydotool", "mousemove", "-x", str(dx), "-y", str(dy)],
            check=True
        )

        time.sleep(0.3)

        subprocess.run(
            ["ydotool", "mousemove", "-x", str(-dx), "-y", str(-dy)],
            check=True
        )

        intervalo = random.randint(30, 60)
        print(f"Movimento realizado. Próximo em {intervalo}s.")

        time.sleep(intervalo)

    except Exception as e:
        print(f"Erro: {e}")
        time.sleep(5)

print("Finalizado.")