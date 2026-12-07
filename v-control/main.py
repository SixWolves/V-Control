import os
import sys

# Garante encoding UTF-8 no console do Windows
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

# Evita contenção excessiva de threads em CPUs x86 compactas (Intel N100 / Core i5)
os.environ.setdefault("OMP_NUM_THREADS", "4")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "4")

from ui.app import VControlCommercialApp


def main():
    app = VControlCommercialApp()
    app.mainloop()


if __name__ == "__main__":
    main()
