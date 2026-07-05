import tkinter as tk

from app.ui_main import CarlaApp


def main() -> None:
    root = tk.Tk()
    CarlaApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
