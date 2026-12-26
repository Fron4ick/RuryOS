"""Пример GUI-приложения на tkinter из стандартной библиотеки."""
import tkinter as tk


def main():
    root = tk.Tk()
    root.title("rury-gui")
    tk.Label(root, text="rury").pack()
    root.mainloop()


if __name__ == "__main__":
    main()
