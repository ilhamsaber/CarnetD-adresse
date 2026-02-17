import re
import csv
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import hashlib
import os
import datetime

# --- MODULE SÉCURITÉ & AUTHENTIFICATION ---

class AuthManager:
    def __init__(self, filename="users.csv"):
        self.filename = filename
        self.users = {} # {username: {'salt': x, 'hash': y, 'role': z}}
        self.load_users()
        # Création du Super Admin par défaut s'il n'existe pas
        if "superadmin" not in self.users:
            self.register_user("superadmin", "admin123", "superadmin")

    def hash_password(self, password, salt=None):
        """Hache le mot de passe avec SHA-256 et un sel."""
        if salt is None:
            salt = os.urandom(16).hex() # Génère un sel aléatoire
        # On combine le sel et le mot de passe
        pwd_hash = hashlib.sha256((salt + password).encode('utf-8')).hexdigest()
        return salt, pwd_hash

    def register_user(self, username, password, role):
        if username in self.users:
            return False, "Utilisateur déjà existant"
        salt, pwd_hash = self.hash_password(password)
        self.users[username] = {'salt': salt, 'hash': pwd_hash, 'role': role}
        self.save_users()
        return True, "Compte créé avec succès"

    def login(self, username, password):
        if username not in self.users:
            return False, None
        user_data = self.users[username]
        # On re-calcule le hash avec le sel stocké
        _, check_hash = self.hash_password(password, user_data['salt'])
        
        if check_hash == user_data['hash']:
            return True, user_data['role']
        return False, None

    def change_password(self, username, new_password):
        if username in self.users:
            salt, pwd_hash = self.hash_password(new_password)
            self.users[username]['salt'] = salt
            self.users[username]['hash'] = pwd_hash
            self.save_users()
            return True
        return False

    def delete_user(self, username):
        if username in self.users:
            del self.users[username]
            self.save_users()
            return True
        return False

    def save_users(self):
        with open(self.filename, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["username", "salt", "hash", "role"])
            for u, data in self.users.items():
                writer.writerow([u, data['salt'], data['hash'], data['role']])

    def load_users(self):
        if not os.path.exists(self.filename): return
        try:
            with open(self.filename, encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    self.users[row["username"]] = {
                        'salt': row["salt"],
                        'hash': row["hash"],
                        'role': row["role"]
                    }
        except Exception: pass

    def get_users_by_role(self, role):
        return [u for u, data in self.users.items() if data['role'] == role]

# --- MODÈLE DONNÉES (MODIFIÉ) ---

class Contact:
    def __init__(self, nom, prenom, email, telephone, rdv=""):
        if not nom.strip(): raise ValueError("Nom obligatoire")
        self.nom = nom.strip().upper()

        if not prenom.strip(): raise ValueError("Prénom obligatoire")
        self.prenom = prenom.strip().capitalize()

        if not re.match(r'^[\w\.-]+@[\w\.-]+\.\w{2,}$', email):
            raise ValueError("Email invalide")
        self.email = email.strip()

        telephone = re.sub(r"\s+", " ", telephone.strip())
        if not re.match(r"^\+\d{1,3} \d{2,3} \d{3} \d{3}$", telephone):
            raise ValueError("Téléphone invalide (ex: +33 600 000 000)")
        self.telephone = telephone
        
        # Gestion des RDV (séparés par des points-virgules dans le CSV)
        self.rdv_list = rdv.split(";") if rdv else []

    def ajouter_rdv(self, date_str):
        self.rdv_list.append(date_str)

    def afficher(self):
        rdv_str = ", ".join(self.rdv_list) if self.rdv_list else "Aucun"
        return f"""
Nom       : {self.nom}
Prénom    : {self.prenom}
Email     : {self.email}
Téléphone : {self.telephone}
RDV       : {rdv_str}
-------------------------"""

class CarnetAdresses:
    def __init__(self):
        self.contacts = {} # Clé = Email (unique pour l'auth)
        self.charger()

    def ajouter(self, c):
        if c.email in self.contacts:
            raise ValueError("Un contact avec cet email existe déjà")
        self.contacts[c.email] = c
        self.sauvegarder()

    def mettre_a_jour(self, c):
        # Pour le cas où le contact modifie ses infos
        self.contacts[c.email] = c
        self.sauvegarder()

    def get_contact_by_email(self, email):
        return self.contacts.get(email)

    def afficher_tous(self):
        if not self.contacts: return "📭 Aucun contact"
        return "\n".join(c.afficher() for c in self.contacts.values())

    def rechercher(self, txt):
        txt = txt.lower()
        res = [c.afficher() for c in self.contacts.values()
               if txt in c.nom.lower() or txt in c.prenom.lower()]
        return "\n".join(res) if res else "❌ Aucun résultat"

    def supprimer(self, txt):
        txt = txt.lower()
        matches = [k for k, c in self.contacts.items()
                   if txt in c.nom.lower() or txt in c.prenom.lower()]
        if len(matches) == 1:
            del self.contacts[matches[0]]
            self.sauvegarder()
            return True
        return "multiple" if len(matches) > 1 else False

    def sauvegarder(self):
        with open("contacts.csv", "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["nom", "prenom", "email", "telephone", "rdv"])
            for c in self.contacts.values():
                rdv_str = ";".join(c.rdv_list)
                writer.writerow([c.nom, c.prenom, c.email, c.telephone, rdv_str])

    def charger(self):
        if not os.path.exists("contacts.csv"): return
        try:
            with open("contacts.csv", encoding="utf-8") as f:
                for row in csv.DictReader(f):
                    c = Contact(row["nom"], row["prenom"], row["email"], row["telephone"], row.get("rdv", ""))
                    self.contacts[c.email] = c
        except Exception: pass

# --- INTERFACE GRAPHIQUE ---

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Application de Gestion Sécurisée")
        self.geometry("700x550")
        self.resizable(False, False)
        self.auth = AuthManager()
        self.carnet = CarnetAdresses()
        self.current_user = None
        self.style = ttk.Style(self)
        self.style.theme_use("clam")
        
        # Conteneur principal pour changer les pages
        self.container = ttk.Frame(self)
        self.container.pack(fill="both", expand=True)
        
        self.show_login()

    def clear_frame(self):
        for widget in self.container.winfo_children():
            widget.destroy()

    # --- ÉCRAN DE CONNEXION ---
    def show_login(self):
        self.clear_frame()
        self.current_user = None
        
        frame = ttk.Frame(self.container, padding=20)
        frame.place(relx=0.5, rely=0.5, anchor="center")

        ttk.Label(frame, text="🔒 Authentification", font=("Segoe UI", 16, "bold")).pack(pady=10)

        ttk.Label(frame, text="Identifiant / Email :").pack(anchor="w")
        entry_user = ttk.Entry(frame, width=30)
        entry_user.pack(pady=5)

        ttk.Label(frame, text="Mot de passe :").pack(anchor="w")
        entry_pass = ttk.Entry(frame, show="*", width=30)
        entry_pass.pack(pady=5)

        def attempt_login():
            user = entry_user.get().strip()
            pwd = entry_pass.get().strip()
            success, role = self.auth.login(user, pwd)
            if success:
                self.current_user = user
                if role == "superadmin": self.show_superadmin_dashboard()
                elif role == "admin": self.show_admin_dashboard()
                elif role == "contact": self.show_contact_dashboard(user) # user est l'email
            else:
                messagebox.showerror("Erreur", "Identifiants incorrects")

        ttk.Button(frame, text="Se connecter", command=attempt_login).pack(pady=10, fill="x")
        ttk.Button(frame, text="Créer un compte (Contact existant)", command=self.show_register_contact).pack(pady=5, fill="x")

    def show_register_contact(self):
        # Inscription pour un contact déjà dans la BD contacts.csv
        reg_win = tk.Toplevel(self)
        reg_win.title("Inscription Contact")
        reg_win.geometry("350x250")
        
        ttk.Label(reg_win, text="Votre Email (déjà enregistré par l'admin) :").pack(pady=5)
        e_mail = ttk.Entry(reg_win, width=30)
        e_mail.pack()
        
        ttk.Label(reg_win, text="Créer un Mot de passe :").pack(pady=5)
        e_pass = ttk.Entry(reg_win, show="*", width=30)
        e_pass.pack()

        def validate_reg():
            email = e_mail.get().strip()
            pwd = e_pass.get().strip()
            
            # 1. Vérifier si l'email existe dans le carnet
            if not self.carnet.get_contact_by_email(email):
                messagebox.showerror("Erreur", "Cet email n'existe pas dans le carnet d'adresses.\nDemandez à un admin de vous ajouter d'abord.")
                return
            
            # 2. Créer le compte utilisateur
            success, msg = self.auth.register_user(email, pwd, "contact")
            if success:
                messagebox.showinfo("Succès", "Compte créé ! Vous pouvez vous connecter.")
                reg_win.destroy()
            else:
                messagebox.showerror("Erreur", msg)

        ttk.Button(reg_win, text="Valider l'inscription", command=validate_reg).pack(pady=15)

    # --- DASHBOARD SUPER ADMIN ---
    def show_superadmin_dashboard(self):
        self.clear_frame()
        ttk.Label(self.container, text="🛠 Dashboard Super Admin", font=("Arial", 16, "bold")).pack(pady=10)
        
        btn_frame = ttk.Frame(self.container)
        btn_frame.pack(pady=10)
        
        list_frame = ttk.Frame(self.container)
        list_frame.pack(fill="both", expand=True, padx=20)
        
        text_area = tk.Text(list_frame, height=15)
        text_area.pack(fill="both")
        
        def refresh_admins():
            text_area.delete(1.0, tk.END)
            admins = self.auth.get_users_by_role("admin")
            text_area.insert(tk.END, "--- LISTE DES ADMINS ---\n")
            for a in admins:
                text_area.insert(tk.END, f"- {a}\n")

        def add_admin():
            win = tk.Toplevel(self)
            win.title("Ajouter Admin")
            ttk.Label(win, text="Nom utilisateur :").pack()
            e_user = ttk.Entry(win); e_user.pack()
            ttk.Label(win, text="Mot de passe provisoire :").pack()
            e_pass = ttk.Entry(win); e_pass.pack()
            def val():
                ok, msg = self.auth.register_user(e_user.get(), e_pass.get(), "admin")
                if ok: refresh_admins(); win.destroy()
                else: messagebox.showerror("Err", msg)
            ttk.Button(win, text="Créer", command=val).pack(pady=5)

        def del_admin():
            u = simpledialog.askstring("Supprimer", "Nom de l'admin à supprimer :")
            if u and self.auth.delete_user(u):
                refresh_admins()
                messagebox.showinfo("OK", "Admin supprimé")

        ttk.Button(btn_frame, text="➕ Ajouter Admin", command=add_admin).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="🗑 Supprimer Admin", command=del_admin).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="❌ Déconnexion", command=self.show_login).pack(side=tk.LEFT, padx=20)
        
        refresh_admins()

    # --- DASHBOARD ADMIN (Gestion Carnet) ---
    def show_admin_dashboard(self):
        self.clear_frame()
        # C'est ici qu'on reprend la logique de votre App originale
        
        top_frame = ttk.Frame(self.container)
        top_frame.pack(fill="x", pady=10)
        ttk.Label(top_frame, text=f"👤 Admin : {self.current_user}", font=("Arial", 12)).pack(side=tk.LEFT, padx=20)
        
        def change_pwd():
            new_p = simpledialog.askstring("Mot de passe", "Nouveau mot de passe :", show="*")
            if new_p:
                self.auth.change_password(self.current_user, new_p)
                messagebox.showinfo("Info", "Mot de passe modifié")

        ttk.Button(top_frame, text="Changer MP", command=change_pwd).pack(side=tk.LEFT)
        ttk.Button(top_frame, text="Déconnexion", command=self.show_login).pack(side=tk.RIGHT, padx=20)

        # Zone texte
        text_widget = tk.Text(self.container, height=15)
        text_widget.pack(padx=20, pady=5)
        
        def refresh_carnet():
            text_widget.delete(1.0, tk.END)
            text_widget.insert(tk.END, self.carnet.afficher_tous())

        # Boutons d'action
        btns = ttk.Frame(self.container)
        btns.pack(pady=10)

        def ajouter_contact():
            def action(entries):
                try:
                    c = Contact(entries["Nom"].get(), entries["Prénom"].get(), entries["Email"].get(), entries["Téléphone"].get())
                    self.carnet.ajouter(c)
                    refresh_carnet()
                except Exception as e: messagebox.showerror("Erreur", str(e))
            self.popup("Ajouter Contact", ["Nom", "Prénom", "Email", "Téléphone"], action)

        def supprimer_contact():
            res = simpledialog.askstring("Supprimer", "Nom ou Prénom du contact :")
            if res:
                ret = self.carnet.supprimer(res)
                if ret is True: refresh_carnet()
                else: messagebox.showwarning("Info", "Pas trouvé ou multiples résultats")

        ttk.Button(btns, text="Ajouter Contact", command=ajouter_contact).pack(side=tk.LEFT, padx=5)
        ttk.Button(btns, text="Supprimer Contact", command=supprimer_contact).pack(side=tk.LEFT, padx=5)
        ttk.Button(btns, text="Actualiser", command=refresh_carnet).pack(side=tk.LEFT, padx=5)
        
        refresh_carnet()

    # --- DASHBOARD CONTACT (Utilisateur final) ---
    def show_contact_dashboard(self, email):
        self.clear_frame()
        contact = self.carnet.get_contact_by_email(email)
        
        ttk.Label(self.container, text=f"Bienvenue {contact.prenom}", font=("Arial", 16)).pack(pady=10)
        
        info_frame = ttk.LabelFrame(self.container, text="Mes Informations")
        info_frame.pack(fill="x", padx=20, pady=10)
        
        lbl_info = tk.Label(info_frame, text=contact.afficher(), justify=tk.LEFT, font=("Consolas", 10))
        lbl_info.pack(pady=10)

        def edit_info():
            def save_changes(e):
                try:
                    # On met à jour l'objet contact
                    contact.nom = e["Nom"].get().upper()
                    contact.prenom = e["Prénom"].get().capitalize()
                    contact.telephone = e["Téléphone"].get()
                    # On ne touche pas à l'email car c'est la clé de liaison
                    self.carnet.mettre_a_jour(contact)
                    lbl_info.config(text=contact.afficher())
                    messagebox.showinfo("Succès", "Informations mises à jour")
                except Exception as err: messagebox.showerror("Erreur", str(err))

            # Pré-remplir la popup
            win = tk.Toplevel(self)
            win.title("Modifier mes infos")
            entries = {}
            fields = {"Nom": contact.nom, "Prénom": contact.prenom, "Téléphone": contact.telephone}
            for i, (lab, val) in enumerate(fields.items()):
                ttk.Label(win, text=lab).grid(row=i, column=0)
                e = ttk.Entry(win); e.insert(0, val); e.grid(row=i, column=1)
                entries[lab] = e
            ttk.Button(win, text="Sauvegarder", command=lambda: [save_changes(entries), win.destroy()]).grid(row=3, columnspan=2, pady=10)

        def reserver_rdv():
            date_rdv = simpledialog.askstring("RDV", "Entrez la date et l'heure (JJ/MM HH:MM) :")
            if date_rdv:
                contact.ajouter_rdv(date_rdv)
                self.carnet.mettre_a_jour(contact)
                lbl_info.config(text=contact.afficher())
                messagebox.showinfo("RDV", "Rendez-vous enregistré !")

        btn_frame = ttk.Frame(self.container)
        btn_frame.pack(pady=20)
        
        ttk.Button(btn_frame, text="🖊 Modifier mes infos", command=edit_info).pack(side=tk.LEFT, padx=10)
        ttk.Button(btn_frame, text="📅 Réserver un RDV", command=reserver_rdv).pack(side=tk.LEFT, padx=10)
        ttk.Button(btn_frame, text="❌ Déconnexion", command=self.show_login).pack(side=tk.LEFT, padx=10)

    # Utilitaire pour les popups
    def popup(self, title, labels, action_callback):
        win = tk.Toplevel(self)
        win.title(title)
        entries = {}
        for i, lab in enumerate(labels):
            ttk.Label(win, text=lab).grid(row=i, column=0, padx=5, pady=5)
            e = ttk.Entry(win)
            e.grid(row=i, column=1, padx=5)
            entries[lab] = e
        ttk.Button(win, text="Valider", command=lambda: [action_callback(entries), win.destroy()]).grid(row=len(labels), columnspan=2, pady=10)

if __name__ == "__main__":
    app = App()
    app.mainloop()