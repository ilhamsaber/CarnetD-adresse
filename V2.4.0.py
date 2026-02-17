import sqlite3
import re
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import hashlib
import os

# --- CHARTE GRAPHIQUE ---
COULEUR_PRIMAIRE = "#007cc3"    # Bleu Espoir
COULEUR_SECONDAIRE = "#e3f2fd"  # Bleu très pâle
COULEUR_ACCENT = "#00bfa5"      # Vert Sarcelle
COULEUR_TEXTE = "#2c3e50"       # Gris sombre
FONT_TITRE = ("Segoe UI", 18, "bold")
FONT_LABEL = ("Segoe UI", 10)
FONT_BTN = ("Segoe UI", 10, "bold")

TXT_MDP_RULES = "⚠️ 8 car. min, Majuscule, Minuscule, Chiffre, Symbole"
DB_NAME = "clinic_hope.db"

# --- GESTION DE LA BASE DE DONNÉES (SQLITE) ---

class DBConnection:
    @staticmethod
    def get_connection():
        conn = sqlite3.connect(DB_NAME)
        conn.row_factory = sqlite3.Row # Permet d'accéder aux colonnes par nom
        return conn

    @staticmethod
    def init_db():
        conn = DBConnection.get_connection()
        cursor = conn.cursor()
        
        # Table Users
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT UNIQUE NOT NULL,
                salt TEXT,
                hash TEXT,
                role TEXT,
                nom TEXT,
                prenom TEXT,
                adresse TEXT,
                telephone TEXT
            )
        """)

        # Table Patients (Dossiers médicaux séparés)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS patients (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT UNIQUE NOT NULL,
                nom TEXT,
                prenom TEXT,
                tel TEXT,
                rdv TEXT
            )
        """)
        conn.commit()
        conn.close()

# Initialisation de la DB au lancement du script
DBConnection.init_db()

# --- GESTION AUTHENTIFICATION ---

class AuthManager:
    def __init__(self):
        # Vérifier si le superadmin existe, sinon le créer
        if not self.user_exists("admin@hope.com"):
            self._force_create_super_admin()

    def user_exists(self, email):
        conn = DBConnection.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT 1 FROM users WHERE email = ?", (email,))
        exists = cursor.fetchone()
        conn.close()
        return exists is not None

    def get_user_by_email(self, email):
        conn = DBConnection.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE email = ?", (email,))
        row = cursor.fetchone()
        conn.close()
        if row:
            return dict(row) # Conversion Row -> Dict
        return None

    def _force_create_super_admin(self):
        salt, pwd_hash = self.hash_password("Admin@123")
        conn = DBConnection.get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO users (email, salt, hash, role, nom, prenom, adresse, telephone)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, ("admin@hope.com", salt, pwd_hash, "superadmin", "DIRECTEUR", "General", "Direction", "+00 000 000 000"))
        conn.commit()
        conn.close()

    def hash_password(self, password, salt=None):
        if salt is None: salt = os.urandom(16).hex()
        pwd_hash = hashlib.sha256((salt + password).encode('utf-8')).hexdigest()
        return salt, pwd_hash

    def validate_phone(self, telephone):
        telephone = re.sub(r"\s+", " ", telephone.strip())
        if not re.match(r"^\+\d{1,3} \d{2,3} \d{3} \d{3}$", telephone):
            return False, "Tél invalide (Format: +33 612 345 678)"
        return True, telephone

    def check_password_complexity(self, password):
        if len(password) < 8: return False, "Min 8 caractères."
        if not re.search(r"[a-z]", password): return False, "Manque une minuscule."
        if not re.search(r"[A-Z]", password): return False, "Manque une MAJUSCULE."
        if not re.search(r"\d", password): return False, "Manque un chiffre."
        if not re.search(r"[@$!%*?&_#\.\,\;\:\-\+\=\(\)\[\]]", password): return False, "Manque un symbole."
        return True, ""

    def create_user(self, email, password, role, nom, prenom, adresse, telephone):
        if self.user_exists(email): return False, "Email déjà utilisé."
        
        valid_p, msg_p = self.check_password_complexity(password)
        if not valid_p: return False, msg_p

        valid_t, res_t = self.validate_phone(telephone)
        if not valid_t: return False, res_t
        telephone = res_t

        salt, pwd_hash = self.hash_password(password)
        
        try:
            conn = DBConnection.get_connection()
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO users (email, salt, hash, role, nom, prenom, adresse, telephone)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (email, salt, pwd_hash, role, nom.upper(), prenom.capitalize(), adresse, telephone))
            conn.commit()
            conn.close()
            return True, "Compte créé."
        except Exception as e:
            return False, str(e)

    def update_user_info(self, email, nom, prenom, adresse, telephone, new_pass=None):
        if not self.user_exists(email): return False, "Utilisateur introuvable."
        
        valid_t, res_t = self.validate_phone(telephone)
        if not valid_t: return False, res_t

        conn = DBConnection.get_connection()
        cursor = conn.cursor()

        try:
            if new_pass:
                valid, msg = self.check_password_complexity(new_pass)
                if not valid: return False, msg
                salt, pwd_hash = self.hash_password(new_pass)
                cursor.execute("""
                    UPDATE users SET nom=?, prenom=?, adresse=?, telephone=?, salt=?, hash=? WHERE email=?
                """, (nom.upper(), prenom.capitalize(), adresse, res_t, salt, pwd_hash, email))
            else:
                cursor.execute("""
                    UPDATE users SET nom=?, prenom=?, adresse=?, telephone=? WHERE email=?
                """, (nom.upper(), prenom.capitalize(), adresse, res_t, email))
            
            conn.commit()
            return True, "Profil mis à jour."
        except Exception as e:
            return False, str(e)
        finally:
            conn.close()

    def login(self, email, password):
        user = self.get_user_by_email(email)
        if not user: return False, None, None
        
        _, check = self.hash_password(password, user['salt'])
        if check == user['hash']:
            return True, user['role'], user
        return False, None, None

    def get_all_admins(self):
        conn = DBConnection.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE role = 'admin'")
        rows = cursor.fetchall()
        conn.close()
        return [dict(row) for row in rows]

# --- GESTION PATIENTS ---

class PatientManager:
    def __init__(self):
        # La DB est initialisée au niveau global, pas besoin de charger un CSV
        pass

    def add_or_update(self, nom, prenom, email, tel, rdv=""):
        tel = re.sub(r"\s+", " ", tel.strip())
        if not re.match(r"^\+\d{1,3} \d{2,3} \d{3} \d{3}$", tel):
            raise ValueError("Téléphone invalide (Format: +33 612 345 678)")

        conn = DBConnection.get_connection()
        cursor = conn.cursor()
        
        # Vérifier si existe pour update ou insert
        cursor.execute("SELECT 1 FROM patients WHERE email = ?", (email,))
        if cursor.fetchone():
            cursor.execute("""
                UPDATE patients SET nom=?, prenom=?, tel=?, rdv=? WHERE email=?
            """, (nom.upper(), prenom.capitalize(), tel, rdv, email))
        else:
            cursor.execute("""
                INSERT INTO patients (nom, prenom, email, tel, rdv) VALUES (?, ?, ?, ?, ?)
            """, (nom.upper(), prenom.capitalize(), email, tel, rdv))
        
        conn.commit()
        conn.close()

    def sync_contact_info(self, email, new_tel):
        conn = DBConnection.get_connection()
        cursor = conn.cursor()
        cursor.execute("UPDATE patients SET tel = ? WHERE email = ?", (new_tel, email))
        conn.commit()
        conn.close()

    def get_patient(self, email):
        conn = DBConnection.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM patients WHERE email = ?", (email,))
        row = cursor.fetchone()
        conn.close()
        return dict(row) if row else None

    def get_all_patients(self):
        conn = DBConnection.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM patients")
        rows = cursor.fetchall()
        conn.close()
        return [dict(row) for row in rows]

# --- UI APP ---

class ClinicHopeApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("🏥 Clinic Hope - Management System (SQLite)")
        self.geometry("1100x700")
        self.state('zoomed') 
        
        self.auth = AuthManager()
        self.patients_db = PatientManager()
        self.current_user = None

        self.setup_styles()
        self.container = tk.Frame(self, bg="white")
        self.container.pack(fill="both", expand=True)
        
        self.show_login()

    def setup_styles(self):
        style = ttk.Style()
        style.theme_use('clam')
        style.configure("TFrame", background="white")
        style.configure("TLabel", background="white", foreground=COULEUR_TEXTE, font=FONT_LABEL)
        style.configure("Header.TLabel", font=("Helvetica", 24, "bold"), foreground=COULEUR_PRIMAIRE)
        style.configure("TButton", background=COULEUR_PRIMAIRE, foreground="white", font=FONT_BTN, borderwidth=0)
        style.map("TButton", background=[('active', COULEUR_ACCENT)])
        style.configure("Accent.TButton", background=COULEUR_ACCENT)
        style.configure("TCheckbutton", background="white", font=("Arial", 9))
        style.configure("Card.TFrame", background="white", relief="raised")

    def clear_view(self):
        for w in self.container.winfo_children(): w.destroy()

    def create_password_entry(self, parent, show_param="•"):
        frame = tk.Frame(parent, bg="white")
        entry = ttk.Entry(frame, show=show_param, width=25)
        entry.pack(side="left", fill="x", expand=True)
        var = tk.BooleanVar()
        def toggle(): entry.config(show="" if var.get() else "•")
        cb = ttk.Checkbutton(frame, text="👁️", variable=var, command=toggle, style="TCheckbutton")
        cb.pack(side="right", padx=5)
        return frame, entry

    # ================= LOGIN =================
    def show_login(self):
        self.clear_view()
        self.current_user = None

        frame = tk.Frame(self.container, bg=COULEUR_SECONDAIRE)
        frame.place(relx=0.5, rely=0.5, anchor="center", width=450, height=550)

        tk.Label(frame, text="🏥 Clinic Hope", bg=COULEUR_SECONDAIRE, fg=COULEUR_PRIMAIRE, font=("Helvetica", 28, "bold")).pack(pady=(40, 10))
        tk.Label(frame, text="Portail Sécurisé", bg=COULEUR_SECONDAIRE, fg="gray", font=("Helvetica", 12)).pack(pady=(0, 30))

        tk.Label(frame, text="Email", bg=COULEUR_SECONDAIRE).pack(anchor="w", padx=40)
        e_email = ttk.Entry(frame, font=("Arial", 11)); e_email.pack(fill="x", padx=40, pady=5)

        tk.Label(frame, text="Mot de passe", bg=COULEUR_SECONDAIRE).pack(anchor="w", padx=40)
        p_frame, e_pass = self.create_password_entry(frame, "•")
        p_frame.config(bg=COULEUR_SECONDAIRE)
        p_frame.pack(fill="x", padx=40, pady=5)

        def do_login():
            ok, role, data = self.auth.login(e_email.get(), e_pass.get())
            if ok:
                self.current_user = data
                if role == "superadmin": self.show_super_admin()
                elif role == "admin": self.show_admin_dashboard()
                elif role == "patient": self.show_patient_dashboard()
            else:
                messagebox.showerror("Erreur", "Identifiants incorrects")

        ttk.Button(frame, text="SE CONNECTER", command=do_login).pack(fill="x", padx=40, pady=20)
        
        tk.Label(frame, text="___________ Nouveaux Patients ___________", bg=COULEUR_SECONDAIRE, fg="gray").pack(pady=10)
        ttk.Button(frame, text="Activer mon compte Patient", style="Accent.TButton", command=self.show_activate_patient).pack(fill="x", padx=40)

    # ================= ACTIVATION PATIENT =================
    def show_activate_patient(self):
        win = tk.Toplevel(self)
        win.title("Activation Compte Patient")
        win.geometry("450x450")
        win.configure(bg="white")

        tk.Label(win, text="Activation Dossier", font=("Arial", 14, "bold"), bg="white", fg=COULEUR_PRIMAIRE).pack(pady=10)
        tk.Label(win, text="Email fourni à l'accueil :", bg="white").pack()
        e_mail = ttk.Entry(win, width=30); e_mail.pack(pady=5)

        tk.Label(win, text="Créez votre Mot de passe :", bg="white").pack(pady=(10,0))
        tk.Label(win, text=TXT_MDP_RULES, bg="white", fg="red", font=("Arial", 7)).pack()
        p_frame, e_p1 = self.create_password_entry(win)
        p_frame.pack(pady=5)
        
        def valider():
            email = e_mail.get().strip()
            pwd = e_p1.get().strip()
            
            patient_data = self.patients_db.get_patient(email)
            if not patient_data:
                messagebox.showerror("Erreur", "Aucun dossier trouvé. Contactez le secrétariat.")
                return

            ok, msg = self.auth.create_user(
                email, pwd, "patient", 
                patient_data['nom'], patient_data['prenom'], "Non renseignée", patient_data['tel']
            )
            if ok:
                messagebox.showinfo("Bienvenue", "Compte activé ! Connectez-vous.")
                win.destroy()
            else:
                messagebox.showerror("Erreur", msg)

        ttk.Button(win, text="Activer le compte", command=valider).pack(pady=20)

    # ================= SUPER ADMIN =================
    def show_super_admin(self):
        self.clear_view()
        
        head = tk.Frame(self.container, bg=COULEUR_PRIMAIRE, height=80)
        head.pack(fill="x")
        tk.Label(head, text="⚙️ Administration RH - Clinic Hope", bg=COULEUR_PRIMAIRE, fg="white", font=FONT_TITRE).pack(side="left", padx=20, pady=20)
        ttk.Button(head, text="Déconnexion", command=self.show_login).pack(side="right", padx=20)

        body = tk.Frame(self.container, bg="white")
        body.pack(fill="both", expand=True, padx=20, pady=20)

        # Formulaire
        form_frame = tk.LabelFrame(body, text=" Embaucher un Admin ", bg="white", font=("Arial", 12, "bold"))
        form_frame.pack(side="left", fill="y", padx=10, ipadx=10, ipady=10)

        entries = {}
        fields = ["Nom", "Prénom", "Adresse", "Téléphone", "Email"]
        
        for f in fields:
            tk.Label(form_frame, text=f, bg="white").pack(anchor="w", pady=(5, 0))
            e = ttk.Entry(form_frame, width=35)
            e.pack(pady=2)
            entries[f] = e
            if f == "Téléphone":
                 tk.Label(form_frame, text="(Format: +33 612 345 678)", font=("Arial", 8), bg="white", fg="gray").pack(anchor="w")

        tk.Label(form_frame, text="Mot de passe", bg="white").pack(anchor="w", pady=(5, 0))
        tk.Label(form_frame, text=TXT_MDP_RULES, bg="white", fg="red", font=("Arial", 7)).pack(anchor="w")
        p_frame, e_pass = self.create_password_entry(form_frame)
        p_frame.pack(pady=2, fill="x")
        entries["Mot de passe"] = e_pass
        
        def add_admin():
            ok, msg = self.auth.create_user(
                entries["Email"].get(), entries["Mot de passe"].get(), "admin",
                entries["Nom"].get(), entries["Prénom"].get(), entries["Adresse"].get(),
                entries["Téléphone"].get()
            )
            if ok:
                messagebox.showinfo("Succès", msg)
                refresh_list()
                for k, e in entries.items(): e.delete(0, tk.END)
            else:
                messagebox.showerror("Erreur", msg)

        ttk.Button(form_frame, text="Créer le Compte", command=add_admin).pack(pady=20, fill="x")

        # Liste Admins
        list_frame = tk.Frame(body, bg="white")
        list_frame.pack(side="right", fill="both", expand=True, padx=10)
        
        tree = ttk.Treeview(list_frame, columns=("nom", "prenom", "email", "tel", "adresse"), show="headings")
        tree.heading("nom", text="Nom"); tree.column("nom", width=100)
        tree.heading("prenom", text="Prénom"); tree.column("prenom", width=100)
        tree.heading("email", text="Email"); tree.column("email", width=150)
        tree.heading("tel", text="Téléphone"); tree.column("tel", width=120)
        tree.heading("adresse", text="Adresse"); tree.column("adresse", width=150)
        tree.pack(fill="both", expand=True)

        def refresh_list():
            for i in tree.get_children(): tree.delete(i)
            # Utilisation de la méthode DB
            for u in self.auth.get_all_admins():
                tree.insert("", "end", values=(u['nom'], u['prenom'], u['email'], u['telephone'], u['adresse']))
        
        refresh_list()

    # ================= ADMIN DASHBOARD =================
    def show_admin_dashboard(self):
        self.clear_view()
        u = self.current_user
        
        nav = tk.Frame(self.container, bg=COULEUR_PRIMAIRE, height=60)
        nav.pack(fill="x")
        tk.Label(nav, text=f"Dr. {u['nom']} {u['prenom']}", bg=COULEUR_PRIMAIRE, fg="white", font=FONT_TITRE).pack(side="left", padx=20)
        
        def edit_my_profile():
            win = tk.Toplevel(self)
            win.title("Modifier mon profil Admin")
            # Récupération fraîche depuis la DB
            fresh_user = self.auth.get_user_by_email(u['email'])

            fields = {"Nom": fresh_user['nom'], "Prénom": fresh_user['prenom'], 
                      "Adresse": fresh_user['adresse'], "Téléphone": fresh_user['telephone']}
            ents = {}
            for i, (k, v) in enumerate(fields.items()):
                tk.Label(win, text=k).grid(row=i, column=0, padx=10, sticky="w")
                e = ttk.Entry(win, width=30); e.insert(0, v); e.grid(row=i, column=1, padx=10, pady=5)
                ents[k] = e
            
            tk.Label(win, text="Nouveau MP (Laisser vide si inchangé):", fg="blue").grid(row=4, column=0, columnspan=2, pady=(10,0))
            tk.Label(win, text=TXT_MDP_RULES, font=("Arial", 7), fg="gray").grid(row=5, column=0, columnspan=2)
            p_frame, e_pass = self.create_password_entry(win, "•")
            p_frame.grid(row=6, column=0, columnspan=2, padx=10, pady=5)

            def save():
                pwd = e_pass.get() if e_pass.get() else None
                ok, msg = self.auth.update_user_info(
                    fresh_user['email'], ents["Nom"].get(), ents["Prénom"].get(), 
                    ents["Adresse"].get(), ents["Téléphone"].get(), pwd
                )
                if ok:
                    if pwd:
                        messagebox.showinfo("Succès", "Mot de passe modifié. Veuillez vous reconnecter.")
                        win.destroy(); self.show_login()
                    else:
                        messagebox.showinfo("Succès", "Informations mises à jour.")
                        self.current_user = self.auth.get_user_by_email(fresh_user['email'])
                        win.destroy(); self.show_admin_dashboard()
                else: 
                    messagebox.showerror("Erreur", msg)
            
            ttk.Button(win, text="Enregistrer", command=save).grid(row=7, columnspan=2, pady=15)

        ttk.Button(nav, text="Mon Profil", command=edit_my_profile).pack(side="right", padx=10, pady=10)
        ttk.Button(nav, text="Déconnexion", command=self.show_login).pack(side="right", padx=10)

        content = tk.Frame(self.container, bg=COULEUR_SECONDAIRE, padx=20, pady=20)
        content.pack(fill="both", expand=True)

        p_frame = tk.Frame(content, bg="white", padx=20, pady=20)
        p_frame.pack(fill="both", expand=True)
        tk.Label(p_frame, text="Gestion des Dossiers Patients", font=("Arial", 16, "bold"), bg="white", fg=COULEUR_PRIMAIRE).pack(anchor="w", pady=(0, 20))

        tools = tk.Frame(p_frame, bg="white")
        tools.pack(fill="x", pady=10)
        e_search = ttk.Entry(tools, width=30); e_search.pack(side="left")
        
        tree = ttk.Treeview(p_frame, columns=("nom", "prenom", "email", "tel", "rdv"), show="headings")
        tree.heading("nom", text="Nom"); tree.heading("prenom", text="Prénom")
        tree.heading("email", text="Email"); tree.heading("tel", text="Tél"); tree.heading("rdv", text="RDV")
        tree.pack(fill="both", expand=True)

        def refresh_p():
            for i in tree.get_children(): tree.delete(i)
            filter_txt = e_search.get().lower()
            # Récupération liste DB
            all_patients = self.patients_db.get_all_patients()
            
            for p in all_patients:
                if filter_txt in p['nom'].lower() or filter_txt in p['email'].lower():
                    tree.insert("", "end", values=(p['nom'], p['prenom'], p['email'], p['tel'], p['rdv']))

        ttk.Button(tools, text="🔍 Chercher", command=refresh_p).pack(side="left", padx=5)

        # ----------------- NOUVEAU DESIGN AJOUT PATIENT -----------------
        def add_p():
            # Configuration de la fenêtre Pop-up
            win = tk.Toplevel(self)
            win.title("Nouveau Patient")
            win.geometry("450x520")
            win.configure(bg="white")
            win.transient(self) # Reste au dessus de la fenêtre principale
            win.grab_set()      # Bloque l'interaction avec la fenêtre principale

            # En-tête stylisé
            header = tk.Frame(win, bg=COULEUR_PRIMAIRE, height=70)
            header.pack(fill="x")
            tk.Label(header, text="👤 Nouveau Dossier Patient", bg=COULEUR_PRIMAIRE, fg="white", 
                     font=("Segoe UI", 16, "bold")).place(relx=0.5, rely=0.5, anchor="center")

            # Corps du formulaire
            form = tk.Frame(win, bg="white", padx=40, pady=20)
            form.pack(fill="both", expand=True)

            form_entries = {}
            
            def create_field(label_txt, key_name):
                # Libellé
                tk.Label(form, text=label_txt, bg="white", fg="#444", font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(10, 5))
                # Champ de saisie plus grand
                ent = ttk.Entry(form, font=("Segoe UI", 11))
                ent.pack(fill="x", ipady=3)
                form_entries[key_name] = ent

            create_field("Nom de famille", "Nom")
            create_field("Prénom", "Prénom")
            create_field("Adresse Email", "Email")
            create_field("Numéro de Téléphone", "Téléphone")
            
            # Note pour le téléphone
            tk.Label(form, text="ℹ️ Format requis: +33 612 345 678", bg="white", fg="gray", font=("Segoe UI", 8, "italic")).pack(anchor="w")

            # Actions (Boutons)
            btn_frame = tk.Frame(win, bg="white", pady=20)
            btn_frame.pack(fill="x")
            
            # Bouton Annuler (Simple)
            ttk.Button(btn_frame, text="Annuler", command=win.destroy).pack(side="left", padx=40)
            
            # Logique de sauvegarde
            def save_p():
                try:
                    self.patients_db.add_or_update(
                        form_entries["Nom"].get(), 
                        form_entries["Prénom"].get(), 
                        form_entries["Email"].get(), 
                        form_entries["Téléphone"].get()
                    )
                    refresh_p()
                    win.destroy()
                    messagebox.showinfo("Succès", "Dossier patient créé avec succès.")
                except ValueError as ve:
                    messagebox.showerror("Format Invalide", str(ve))
                except Exception as e:
                    messagebox.showerror("Erreur", "Vérifiez les champs.")

            # Bouton Valider (Accentué)
            ttk.Button(btn_frame, text="✅ Créer Dossier", style="Accent.TButton", command=save_p).pack(side="right", padx=40)

        # ----------------------------------------------------------------

        ttk.Button(tools, text="➕ Nouveau Dossier", command=add_p).pack(side="right")
        refresh_p()

    # ================= PATIENT DASHBOARD =================
    def show_patient_dashboard(self):
        self.clear_view()
        u = self.current_user
        p_data = self.patients_db.get_patient(u['email'])
        
        tk.Label(self.container, text=f"Espace Patient : {u['prenom']}", font=FONT_TITRE, bg="white", fg=COULEUR_PRIMAIRE).pack(pady=30)
        
        card = tk.Frame(self.container, bg=COULEUR_SECONDAIRE, padx=30, pady=30)
        card.pack()
        
        tk.Label(card, text="MES INFORMATIONS", font=("Arial", 12, "bold"), bg=COULEUR_SECONDAIRE).pack(pady=(0,10))
        
        infos = f"""
        Nom      : {u['nom']}
        Prénom   : {u['prenom']}
        Email    : {u['email']}
        Téléphone: {u['telephone']}
        Adresse  : {u.get('adresse', 'Non renseignée')}
        
        📅 RDV à venir : {p_data.get('rdv', 'Aucun') if p_data else 'Aucun'}
        """
        tk.Label(card, text=infos, justify="left", font=("Consolas", 11), bg=COULEUR_SECONDAIRE).pack()

        def edit_profile():
            win = tk.Toplevel(self)
            win.title("Modifier mes coordonnées")
            fresh_u = self.auth.get_user_by_email(u['email'])

            tk.Label(win, text="Adresse :").pack(anchor="w", padx=10)
            e_adr = ttk.Entry(win, width=30); e_adr.pack(padx=10); e_adr.insert(0, fresh_u['adresse'])

            tk.Label(win, text="Téléphone :").pack(anchor="w", padx=10)
            e_tel = ttk.Entry(win, width=30); e_tel.pack(padx=10); e_tel.insert(0, fresh_u['telephone'])

            tk.Label(win, text="Nouveau Mot de passe (Optionnel) :", fg="blue").pack(pady=(10,0))
            tk.Label(win, text=TXT_MDP_RULES, font=("Arial",7), fg="gray").pack()
            p_frame, e_new_p = self.create_password_entry(win)
            p_frame.pack()

            def save():
                pwd = e_new_p.get() if e_new_p.get() else None
                ok, msg = self.auth.update_user_info(
                    fresh_u['email'], fresh_u['nom'], fresh_u['prenom'], 
                    e_adr.get(), e_tel.get(), pwd
                )
                if ok:
                    self.patients_db.sync_contact_info(fresh_u['email'], e_tel.get())
                    if pwd:
                        messagebox.showinfo("Succès", "Mot de passe changé. Veuillez vous reconnecter.")
                        win.destroy(); self.show_login()
                    else:
                        messagebox.showinfo("Succès", "Coordonnées mises à jour.")
                        self.current_user = self.auth.get_user_by_email(fresh_u['email'])
                        win.destroy(); self.show_patient_dashboard()
                else:
                    messagebox.showerror("Erreur", msg)

            ttk.Button(win, text="Enregistrer Modifications", command=save).pack(pady=15)

        ttk.Button(card, text="🖊️ Modifier mes infos / Mot de passe", command=edit_profile).pack(pady=(20,0))
        ttk.Button(self.container, text="Se Déconnecter", command=self.show_login).pack(pady=30)

if __name__ == "__main__":
    app = ClinicHopeApp()
    app.mainloop()