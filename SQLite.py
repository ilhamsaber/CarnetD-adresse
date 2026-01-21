import re
import csv
import sqlite3
import tkinter as tk
from tkinter import ttk, messagebox

class Contact:
    def __init__(self, nom, prenom, email, telephone):
        if not nom.strip():
            raise ValueError("Nom obligatoire")
        self.nom = nom.strip().upper()

        if not prenom.strip():
            raise ValueError("Prénom obligatoire")
        self.prenom = prenom.strip().capitalize()

        if not re.match(r'^[\w\.-]+@[\w\.-]+\.\w{2,}$', email):
            raise ValueError("Email invalide")
        self.email = email.strip()

        telephone = re.sub(r"\s+", " ", telephone.strip())
        if not re.match(r"^\+\d{1,3} \d{2,3} \d{3} \d{3}$", telephone):
            raise ValueError("Téléphone invalide")
        self.telephone = telephone


# =========================
# BASE DE DONNÉES SQLITE
# =========================
class Database:
    def __init__(self):
        self.conn = sqlite3.connect("contacts.db")
        self.create_tables()

    def create_tables(self):
        cur = self.conn.cursor()

        cur.execute("""
        CREATE TABLE IF NOT EXISTS contacts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nom TEXT NOT NULL,
            prenom TEXT NOT NULL,
            email TEXT NOT NULL,
            telephone TEXT NOT NULL
        )
        """)

        cur.execute("""
        CREATE TABLE IF NOT EXISTS admins (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE,
            password TEXT
        )
        """)

        self.conn.commit()



class CarnetAdresses:
    def __init__(self):
        self.db = Database()

    def ajouter(self, c):
        cur = self.db.conn.cursor()
        cur.execute("""
        INSERT INTO contacts (nom, prenom, email, telephone)
        VALUES (?, ?, ?, ?)
        """, (c.nom, c.prenom, c.email, c.telephone))
        self.db.conn.commit()

    def afficher(self):
        cur = self.db.conn.cursor()
        cur.execute("SELECT nom, prenom, email, telephone FROM contacts")
        rows = cur.fetchall()

        if not rows:
            return "Aucun contact"

        return "\n".join(
            f"Nom       : {r[0]}\n"
            f"Prénom    : {r[1]}\n"
            f"Email     : {r[2]}\n"
            f"Téléphone : {r[3]}\n"
            "-----------------------------"
            for r in rows
        )

    def rechercher(self, txt):
        txt = f"%{txt}%"
        cur = self.db.conn.cursor()
        cur.execute("""
        SELECT nom, prenom, email, telephone
        FROM contacts
        WHERE nom LIKE ? OR prenom LIKE ?
        """, (txt, txt))
        rows = cur.fetchall()

        if not rows:
            return "Aucun résultat"

        return "\n".join(
            f"Nom       : {r[0]}\n"
            f"Prénom    : {r[1]}\n"
            f"Email     : {r[2]}\n"
            f"Téléphone : {r[3]}\n"
            "-----------------------------"
            for r in rows
        )

    def supprimer(self, txt):
        txt = f"%{txt}%"
        cur = self.db.conn.cursor()
        cur.execute("""
        DELETE FROM contacts
        WHERE nom LIKE ? OR prenom LIKE ?
        """, (txt, txt))
        self.db.conn.commit()
        return cur.rowcount > 0

    def exporter_csv(self):
        cur = self.db.conn.cursor()
        cur.execute("SELECT nom, prenom, email, telephone FROM contacts")
        rows = cur.fetchall()

        with open("contacts_export.csv", "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["Nom", "Prénom", "Email", "Téléphone"])
            writer.writerows(rows)



class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Carnet d’Adresses - SQLite")
        self.geometry("700x500")
        self.resizable(False, False)

        self.carnet = CarnetAdresses()
        self.create_widgets()
        self.refresh()

    def create_widgets(self):
        ttk.Label(
            self,
            text="Carnet d’Adresses (SQLite)",
            font=("Segoe UI", 18, "bold")
        ).pack(pady=10)

        self.text = tk.Text(self, width=80, height=18, font=("Consolas", 10))
        self.text.pack()

        frame = ttk.Frame(self)
        frame.pack(pady=15)

        ttk.Button(frame, text="Ajouter", command=self.ajouter).grid(row=0, column=0, padx=5)
        ttk.Button(frame, text="Rechercher", command=self.rechercher).grid(row=0, column=1, padx=5)
        ttk.Button(frame, text="Supprimer", command=self.supprimer).grid(row=0, column=2, padx=5)
        ttk.Button(frame, text="Exporter CSV", command=self.exporter).grid(row=0, column=3, padx=5)
        ttk.Button(frame, text="Quitter", command=self.quit).grid(row=0, column=4, padx=5)

    def refresh(self):
        self.text.delete(1.0, tk.END)
        self.text.insert(tk.END, self.carnet.afficher())

    def popup(self, title, labels, action):
        win = tk.Toplevel(self)
        win.title(title)
        win.resizable(False, False)

        entries = {}
        for i, lab in enumerate(labels):
            ttk.Label(win, text=lab).grid(row=i, column=0, padx=10, pady=5)
            e = ttk.Entry(win, width=30)
            e.grid(row=i, column=1, padx=10)
            entries[lab] = e

        ttk.Button(win, text="Valider", command=lambda: action(entries, win))\
            .grid(row=len(labels), column=0, columnspan=2, pady=10)

    def ajouter(self):
        def action(e, win):
            try:
                c = Contact(
                    e["Nom"].get(),
                    e["Prénom"].get(),
                    e["Email"].get(),
                    e["Téléphone"].get()
                )
                self.carnet.ajouter(c)
                self.refresh()
                win.destroy()
                messagebox.showinfo("Succès", "Contact ajouté")
            except Exception as err:
                messagebox.showerror("Erreur", err)

        self.popup("Ajouter un contact",
                   ["Nom", "Prénom", "Email", "Téléphone"],
                   action)

    def rechercher(self):
        def action(e, win):
            self.text.delete(1.0, tk.END)
            self.text.insert(tk.END, self.carnet.rechercher(e["Recherche"].get()))
            win.destroy()

        self.popup("Rechercher", ["Recherche"], action)

    def supprimer(self):
        def action(e, win):
            if not messagebox.askyesno("Confirmation", "Supprimer ce contact ?"):
                return
            if self.carnet.supprimer(e["Nom / Prénom"].get()):
                self.refresh()
                messagebox.showinfo("Succès", "Contact supprimé")
            else:
                messagebox.showerror("Erreur", "Contact introuvable")
            win.destroy()

        self.popup("Supprimer", ["Nom / Prénom"], action)

    def exporter(self):
        self.carnet.exporter_csv()
        messagebox.showinfo("Export", "Contacts exportés en CSV")



if __name__ == "__main__":
    app = App()
    app.mainloop()
