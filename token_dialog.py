"""Local masked input used only when the operator needs a paste control."""
import tkinter as tk
from tkinter import ttk
import webbrowser


def read_from_dialog(on_open=None):
    window = tk.Tk()
    window.title("Startup Lab — Paste bot token")
    window.resizable(False, False)
    panel = ttk.Frame(window, padding=18)
    panel.grid()
    ttk.Label(panel, text="Copy the setup bot token, then click Paste.").grid(
        row=0, column=0, columnspan=2, sticky="w")
    field = ttk.Entry(panel, show="●", width=42, exportselection=False)
    field.grid(row=1, column=0, pady=12, padx=(0, 8))
    feedback = tk.StringVar()
    ttk.Label(panel, textvariable=feedback, wraplength=300).grid(row=2, column=0, sticky="w")
    result = None

    def paste():
        # Read only on an explicit Paste click. Clear stale input on failed paste.
        field.delete(0, tk.END)
        try:
            copied = window.clipboard_get()
        except tk.TclError:
            feedback.set("Clipboard has no text. Copy the token from Discord's Bot page, then click Paste.")
            return
        field.insert(0, copied.strip())
        feedback.set("Click Connect to sign in." if field.get() else "Clipboard is empty.")

    def connect(event=None):
        nonlocal result
        value = field.get().strip().removeprefix("Bot ").strip()
        if not value:
            feedback.set("The token field is empty.")
            return
        if value.isdecimal() or "://" in value or any(c.isspace() for c in value):
            feedback.set("Copy the bot token from Applications → your app → Bot → Token.")
            return
        result = value
        field.delete(0, tk.END)
        window.destroy()

    ttk.Button(panel, text="Paste", command=paste).grid(row=1, column=1)
    ttk.Button(panel, text="Connect", command=connect).grid(row=2, column=1)
    ttk.Button(panel, text="Open Discord Developer Portal",
               command=lambda: webbrowser.open("https://discord.com/developers/applications")).grid(
                   row=3, column=0, sticky="w", pady=(12, 0))
    window.bind("<Return>", connect)
    window.bind("<Escape>", lambda _: window.destroy())
    window.update_idletasks()
    x = (window.winfo_screenwidth() - window.winfo_width()) // 2
    y = (window.winfo_screenheight() - window.winfo_height()) // 2
    window.geometry(f"+{x}+{y}")
    window.attributes("-topmost", True)
    window.after(350, lambda: window.attributes("-topmost", False))
    field.focus_force()
    if on_open:
        window.after_idle(on_open)
    window.mainloop()
    if not result:
        raise RuntimeError("Private input cancelled.")
    return result
