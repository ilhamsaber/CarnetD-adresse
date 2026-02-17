import sqlite3
import hashlib
import os

def hash_password(password, salt=None):
    if salt is None: salt = os.urandom(16).hex()
    pwd_hash = hashlib.sha256((salt + password).encode('utf-8')).hexdigest()
    return salt, pwd_hash

connection = sqlite3.connect('database.db')
cursor = connection.cursor()

# --- 1. TABLE USERS (Pour la connexion) ---
cursor.execute('''
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        email TEXT UNIQUE NOT NULL,
        salt TEXT NOT NULL,
        hash TEXT NOT NULL,
        role TEXT NOT NULL,
        nom TEXT,
        prenom TEXT,
        adresse TEXT,
        telephone TEXT
    )
''')

# --- 2. TABLE PATIENTS (Pour la liste de contacts gérée par l'admin) ---
cursor.execute('''
    CREATE TABLE IF NOT EXISTS patients (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        categorie TEXT,
        nom TEXT,
        prenom TEXT,
        fonction TEXT,
        email TEXT UNIQUE,
        telephone TEXT,
        adresse TEXT,
        rdv TEXT
    )
''')

# --- 3. TABLE RENDEZ_VOUS (Pour le calendrier) ---
cursor.execute('''
    CREATE TABLE IF NOT EXISTS rendez_vous (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        email_patient TEXT,
        date_rdv TEXT,
        heure_rdv TEXT,
        status TEXT
    )
''')

# --- 4. CRÉATION D'UN SUPER ADMIN PAR DÉFAUT ---
# Cela vous permettra de vous connecter tout de suite
email_admin = "superadmin@hospital.com"
mdp_admin = "Admin@123" # Mot de passe par défaut (Respecte la complexité)

# On vérifie si l'admin existe déjà
admin_exist = cursor.execute("SELECT * FROM users WHERE email = ?", (email_admin,)).fetchone()

if not admin_exist:
    salt, h_pwd = hash_password(mdp_admin)
    cursor.execute("""
        INSERT INTO users (email, salt, hash, role, nom, prenom, adresse, telephone)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (email_admin, salt, h_pwd, 'superadmin', 'ADMIN', 'Principal', 'Bureau', '0000000000'))
    print(f"✅ Super Admin créé : {email_admin} / {mdp_admin}")
else:
    print("ℹ️ Le Super Admin existe déjà.")

connection.commit()
connection.close()
print("✅ Base de données et tables initialisées avec succès !")