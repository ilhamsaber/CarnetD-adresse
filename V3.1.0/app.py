from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_mail import Mail, Message
import sqlite3
import hashlib
import os
import re
from datetime import datetime

app = Flask(__name__)
app.secret_key = "cle_secrete_super_securisee"

# --- CONFIG MAIL (GMAIL) ---
app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USERNAME'] = 'ton_email@gmail.com' 
app.config['MAIL_PASSWORD'] = 'ton_mot_de_passe_application' 
app.config['MAIL_DEFAULT_SENDER'] = 'ton_email@gmail.com'

mail = Mail(app)

# --- FONCTIONS UTILES ---
def get_db_connection():
    conn = sqlite3.connect('database.db')
    conn.row_factory = sqlite3.Row
    return conn

def hash_password(password, salt=None):
    if salt is None: 
        salt = os.urandom(16).hex()
    pwd_hash = hashlib.sha256((salt + password).encode('utf-8')).hexdigest()
    return salt, pwd_hash

def check_password_complexity(password):
    if len(password) < 8: 
        return False, "8 caractères minimum."
    if not re.search(r"[a-z]", password): 
        return False, "Manque une minuscule."
    if not re.search(r"[A-Z]", password): 
        return False, "Manque une MAJUSCULE."
    if not re.search(r"\d", password): 
        return False, "Manque un chiffre."
    return True, ""

def login_required(role_required=None):
    if 'user_id' not in session: 
        return False
    if role_required and session.get('role') != role_required: 
        return False
    return True

# --- FONCTION POUR WHATSAPP ---
def clean_phone_for_whatsapp(phone):
    if not phone: 
        return ""
    clean = re.sub(r'\D', '', phone)
    if clean.startswith('0'):
        clean = '212' + clean[1:] 
    return clean

app.jinja_env.globals.update(clean_phone=clean_phone_for_whatsapp)

# --- INITIALISATION DE LA BDD ---
def init_db():
    conn = get_db_connection()
    c = conn.cursor()
    
    c.execute('''CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        email TEXT UNIQUE NOT NULL,
        salt TEXT NOT NULL,
        hash TEXT NOT NULL,
        role TEXT NOT NULL,
        nom TEXT,
        prenom TEXT,
        adresse TEXT,
        telephone TEXT
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS patients (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        categorie TEXT,
        nom TEXT,
        prenom TEXT,
        fonction TEXT,
        email TEXT UNIQUE,
        telephone TEXT,
        adresse TEXT,
        rdv TEXT
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS rendez_vous (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        email_patient TEXT,
        date_rdv TEXT,
        heure_rdv TEXT,
        status TEXT
    )''')

    super_admin = c.execute("SELECT * FROM users WHERE role = 'superadmin'").fetchone()
    if not super_admin:
        print("⚠️ Création du Super Admin par défaut...")
        salt, h_pwd = hash_password("Admin123!")
        c.execute("INSERT INTO users (email, salt, hash, role, nom, prenom) VALUES (?, ?, ?, ?, ?, ?)",
                  ("super@admin.com", salt, h_pwd, "superadmin", "SUPER", "Admin"))
        conn.commit()
        print("✅ Super Admin créé : super@admin.com / Admin123!")

    conn.commit()
    conn.close()

# --- ROUTES PRINCIPALES ---
@app.route('/')
def home():
    if 'user_id' in session:
        role = session['role']
        if role == 'superadmin': 
            return redirect(url_for('super_admin'))
        if role == 'admin': 
            return redirect(url_for('dashboard'))
        if role == 'patient': 
            return redirect(url_for('patient_home'))
    return render_template('home.html')

# --- AUTHENTIFICATION ---
@app.route('/login_patient', methods=['GET', 'POST'])
def login_patient():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        conn = get_db_connection()
        user = conn.execute("SELECT * FROM users WHERE email = ? AND role = 'patient'", (email,)).fetchone()
        conn.close()

        if user:
            salt = user['salt']
            _, check = hash_password(password, salt)
            if check == user['hash']:
                session['user_id'] = user['id']
                session['role'] = user['role']
                session['nom'] = user['nom']
                session['email'] = user['email']
                flash(f'Bonjour {user["prenom"]}, ravie de vous revoir !', 'success')
                return redirect(url_for('patient_home'))
        flash('Email inconnu ou mot de passe incorrect.', 'danger')
    return render_template('login_patient.html')

@app.route('/login_admin', methods=['GET', 'POST'])
def login_admin():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        conn = get_db_connection()
        user = conn.execute("SELECT * FROM users WHERE email = ? AND role = 'admin'", (email,)).fetchone()
        conn.close()

        if user:
            salt = user['salt']
            _, check = hash_password(password, salt)
            if check == user['hash']:
                session['user_id'] = user['id']
                session['role'] = user['role']
                session['nom'] = user['nom']
                return redirect(url_for('dashboard'))
        flash('Accès refusé.', 'danger')
    return render_template('login_admin.html')

@app.route('/login_superadmin', methods=['GET', 'POST'])
def login_superadmin():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        conn = get_db_connection()
        user = conn.execute("SELECT * FROM users WHERE email = ? AND role = 'superadmin'", (email,)).fetchone()
        conn.close()

        if user:
            salt = user['salt']
            _, check = hash_password(password, salt)
            if check == user['hash']:
                session['user_id'] = user['id']
                session['role'] = user['role']
                session['nom'] = user['nom']
                return redirect(url_for('super_admin'))
        flash('Connexion SuperAdmin échouée.', 'danger')
    return render_template('login_superadmin.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('Vous êtes déconnecté.', 'info')
    return redirect(url_for('home'))

# --- SUPER ADMIN : GESTION DES ADMINS ---
@app.route('/super_admin', methods=['GET', 'POST'])
def super_admin():
    if not login_required('superadmin'): 
        return redirect(url_for('home'))
    conn = get_db_connection()
    
    if request.method == 'POST':
        try:
            nom = request.form['nom'].upper()
            prenom = request.form['prenom']
            email = request.form['email']
            tel = request.form.get('telephone', '')
            adresse = request.form.get('adresse', '')
            mdp = request.form['password']
            
            valid, msg = check_password_complexity(mdp)
            if not valid:
                flash(msg, 'danger')
            else:
                salt, h_pwd = hash_password(mdp)
                conn.execute("INSERT INTO users (email, salt, hash, role, nom, prenom, adresse, telephone) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                             (email, salt, h_pwd, 'admin', nom, prenom, adresse, tel))
                conn.commit()
                flash('Administrateur ajouté !', 'success')
        except sqlite3.IntegrityError:
            flash('Cet email existe déjà.', 'danger')

    admins = conn.execute("SELECT * FROM users WHERE role = 'admin'").fetchall()
    conn.close()
    return render_template('super_admin.html', admins=admins)

@app.route('/delete_admin/<int:id>', methods=['POST'])
def delete_admin(id):
    if not login_required('superadmin'): 
        return redirect(url_for('home'))
    if id == session['user_id']:
        flash("Action impossible.", "danger")
        return redirect(url_for('super_admin'))
    conn = get_db_connection()
    conn.execute("DELETE FROM users WHERE id = ?", (id,))
    conn.commit()
    conn.close()
    flash("Administrateur supprimé.", "warning")
    return redirect(url_for('super_admin'))

@app.route('/edit_admin/<int:id>', methods=['GET', 'POST'])
def edit_admin(id):
    if not login_required('superadmin'): 
        return redirect(url_for('home'))
    conn = get_db_connection()
    admin = conn.execute("SELECT * FROM users WHERE id = ?", (id,)).fetchone()

    if request.method == 'POST':
        nom = request.form['nom'].upper()
        prenom = request.form['prenom']
        email = request.form['email']
        tel = request.form.get('telephone', '')
        adresse = request.form.get('adresse', '')
        mdp = request.form['password']

        if mdp:
            valid, msg = check_password_complexity(mdp)
            if not valid:
                flash(msg, 'danger')
                conn.close()
                return redirect(url_for('edit_admin', id=id))
            salt, h_pwd = hash_password(mdp)
            conn.execute("UPDATE users SET nom=?, prenom=?, email=?, telephone=?, adresse=?, salt=?, hash=? WHERE id=?", 
                         (nom, prenom, email, tel, adresse, salt, h_pwd, id))
        else:
            conn.execute("UPDATE users SET nom=?, prenom=?, email=?, telephone=?, adresse=? WHERE id=?", 
                         (nom, prenom, email, tel, adresse, id))
        conn.commit()
        conn.close()
        flash("Admin modifié.", "success")
        return redirect(url_for('super_admin'))
    conn.close()
    return render_template('edit_admin.html', admin=admin)

# --- ADMIN DASHBOARD : GESTION PATIENTS ---
@app.route('/dashboard', methods=['GET', 'POST'])
def dashboard():
    if not login_required('admin'): 
        return redirect(url_for('home'))
    conn = get_db_connection()
    
    if request.method == 'POST' and 'add_contact' in request.form:
        try:
            conn.execute(
                """INSERT INTO patients 
                   (categorie, nom, prenom, fonction, email, telephone, adresse, rdv) 
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    request.form.get('categorie'), 
                    request.form.get('nom').upper(), 
                    request.form.get('prenom'), 
                    request.form.get('fonction', ''), 
                    request.form.get('email'), 
                    request.form.get('telephone', ''), 
                    request.form.get('adresse', ''), 
                    ""
                )
            )
            conn.commit()
            flash('Contact ajouté avec succès.', 'success')
        except sqlite3.IntegrityError:
            flash('Un contact existe déjà avec cet email.', 'danger')

    search = request.args.get('search', '')
    if search:
        patients = conn.execute("SELECT * FROM patients WHERE nom LIKE ? OR email LIKE ? OR categorie LIKE ?", 
                                (f'%{search}%', f'%{search}%', f'%{search}%')).fetchall()
    else:
        patients = conn.execute("SELECT * FROM patients").fetchall()

    rendez_vous_list = conn.execute("""
        SELECT r.id, r.date_rdv, r.heure_rdv, r.status, r.email_patient, p.nom, p.prenom, p.telephone
        FROM rendez_vous r
        LEFT JOIN patients p ON r.email_patient = p.email
        ORDER BY r.date_rdv, r.heure_rdv
    """).fetchall()
    conn.close()
    return render_template('dashboard.html', patients=patients, rendez_vous_list=rendez_vous_list)

@app.route('/delete_contact/<int:id>', methods=['POST'])
def delete_contact(id):
    if not login_required('admin'): 
        return redirect(url_for('home'))
    conn = get_db_connection()
    patient = conn.execute("SELECT email FROM patients WHERE id = ?", (id,)).fetchone()
    if patient:
        email_patient = patient['email']
        conn.execute("DELETE FROM patients WHERE id = ?", (id,))
        conn.execute("DELETE FROM rendez_vous WHERE email_patient = ?", (email_patient,))
        conn.execute("DELETE FROM users WHERE email = ? AND role = 'patient'", (email_patient,))
        conn.commit()
        flash("Dossier, compte et rendez-vous supprimés définitivement.", "warning")
    conn.close()
    return redirect(url_for('dashboard'))

@app.route('/edit_contact/<int:id>', methods=['GET', 'POST'])
def edit_contact(id):
    if not login_required('admin'): 
        return redirect(url_for('home'))
    conn = get_db_connection()
    contact = conn.execute("SELECT * FROM patients WHERE id = ?", (id,)).fetchone()
    if request.method == 'POST':
        conn.execute("""
            UPDATE patients 
            SET categorie=?, nom=?, prenom=?, fonction=?, telephone=?, adresse=?, rdv=?
            WHERE id=?
        """, (
            request.form.get('categorie'), 
            request.form.get('nom').upper(), 
            request.form.get('prenom'),
            request.form.get('fonction', ''), 
            request.form.get('telephone', ''), 
            request.form.get('adresse', ''), 
            request.form.get('rdv', ''), 
            id
        ))
        conn.commit()
        conn.close()
        flash("Modifications enregistrées.", "success")
        return redirect(url_for('dashboard'))
    conn.close()
    return render_template('edit_contact.html', contact=contact)

# --- RDV & EMAILS ---
@app.route('/update_rdv_status/<int:id>/<action>')
def update_rdv_status(id, action):
    if not login_required('admin'): 
        return redirect(url_for('home'))
    conn = get_db_connection()
    nouveau_statut = "Confirmé" if action == 'confirm' else "Refusé"
    conn.execute("UPDATE rendez_vous SET status = ? WHERE id = ?", (nouveau_statut, id))
    conn.commit()
    conn.close()
    flash(f"Rendez-vous {nouveau_statut}.", "success" if action=='confirm' else "warning")
    return redirect(url_for('dashboard'))

@app.route('/admin_delete_rdv/<int:id>')
def admin_delete_rdv(id):
    if not login_required('admin'): 
        return redirect(url_for('home'))
    conn = get_db_connection()
    conn.execute("DELETE FROM rendez_vous WHERE id = ?", (id,))
    conn.commit()
    conn.close()
    flash("Rendez-vous effacé de l'historique.", "info")
    return redirect(url_for('dashboard'))

@app.route('/send_email/<email_patient>', methods=['GET', 'POST'])
def send_email_route(email_patient):
    if not login_required('admin'): 
        return redirect(url_for('home'))
    conn = get_db_connection()
    patient = conn.execute("SELECT * FROM patients WHERE email = ?", (email_patient,)).fetchone()
    conn.close()

    if request.method == 'POST':
        try:
            msg = Message(subject=request.form['subject'], recipients=[email_patient])
            msg.body = request.form['message']
            mail.send(msg)
            flash(f"Email envoyé à {patient['prenom']} !", "success")
            return redirect(url_for('dashboard'))
        except Exception as e:
            flash(f"Erreur : {str(e)}", "danger")
    return render_template('send_email.html', patient=patient)

# --- ESPACE PATIENT ---
@app.route('/appointment', methods=['GET', 'POST'])
def appointment():
    if not login_required('patient'): 
        return redirect(url_for('home'))
    
    conn = get_db_connection()
    email_patient = session['email']
    user = conn.execute("SELECT * FROM users WHERE id = ?", (session['user_id'],)).fetchone()
    mes_rdv = conn.execute("SELECT * FROM rendez_vous WHERE email_patient = ? ORDER BY date_rdv DESC", (email_patient,)).fetchall()

    date_choisie = request.args.get('date_selectionnee', datetime.now().strftime('%Y-%m-%d'))
    date_today = datetime.now().strftime('%Y-%m-%d')
    
    horaires_base = ["09:00", "09:30", "10:00", "10:30", "11:00", "11:30", 
                     "14:00", "14:30", "15:00", "15:30", "16:00", "16:30", "17:00"]

    rdv_pris = conn.execute("SELECT heure_rdv FROM rendez_vous WHERE date_rdv = ? AND status != 'Refusé' AND status != 'Annulé par patient'", (date_choisie,)).fetchall()
    heures_prises = [row['heure_rdv'] for row in rdv_pris]

    creneaux_disponibles = []
    for h in horaires_base:
        etat = 'libre' if h not in heures_prises else 'occupe'
        creneaux_disponibles.append({'heure': h, 'etat': etat})

    if request.method == 'POST' and 'book_slot' in request.form:
        date_finale = request.form['date_hidden']
        heure_finale = request.form['heure_hidden']
        
        check = conn.execute("SELECT * FROM rendez_vous WHERE date_rdv=? AND heure_rdv=? AND status != 'Refusé' AND status != 'Annulé par patient'", (date_finale, heure_finale)).fetchone()
        if check:
            flash("Créneau déjà pris.", "danger")
        else:
            conn.execute("INSERT INTO rendez_vous (email_patient, date_rdv, heure_rdv, status) VALUES (?, ?, ?, ?)",
                         (email_patient, date_finale, heure_finale, 'En attente'))
            conn.commit()
            flash(f"✅ Demande envoyée pour le {date_finale} à {heure_finale}", "success")
            conn.close()
            return redirect(url_for('appointment', date_selectionnee=date_finale))

    conn.close()
    return render_template('appointment.html', creneaux=creneaux_disponibles, date_choisie=date_choisie, date_today=date_today, mes_rdv=mes_rdv, user=user)

@app.route('/delete_rdv/<int:id>', methods=['POST'])
def delete_rdv(id):
    if not login_required('patient'): 
        return redirect(url_for('home'))
    conn = get_db_connection()
    conn.execute("UPDATE rendez_vous SET status = 'Annulé par patient' WHERE id = ? AND email_patient = ?", (id, session['email']))
    conn.commit()
    conn.close()
    flash("Rendez-vous annulé.", "info")
    return redirect(url_for('appointment'))

@app.route('/patient')
def patient_home():
    if not login_required('patient'): 
        return redirect(url_for('home'))
    conn = get_db_connection()
    user = conn.execute("SELECT * FROM users WHERE id = ?", (session['user_id'],)).fetchone()
    rdv = conn.execute("SELECT * FROM rendez_vous WHERE email_patient = ? AND status != 'Refusé' AND status != 'Annulé par patient' ORDER BY date_rdv DESC LIMIT 1", (user['email'],)).fetchone()
    conn.close()
    return render_template('patient.html', user=user, rdv=rdv)

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        email = request.form['email']
        mdp = request.form['password']
        conn = get_db_connection()
        dossier = conn.execute("SELECT * FROM patients WHERE email = ?", (email,)).fetchone()
        
        if not dossier:
            flash("Aucun dossier médical trouvé avec cet email.", "danger")
        else:
            valid, msg = check_password_complexity(mdp)
            if not valid:
                flash(msg, 'danger')
            else:
                try:
                    salt, h_pwd = hash_password(mdp)
                    conn.execute("INSERT INTO users (email, salt, hash, role, nom, prenom, adresse, telephone) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                                 (email, salt, h_pwd, 'patient', dossier['nom'], dossier['prenom'], dossier['adresse'], dossier['telephone']))
                    conn.commit()
                    flash("Compte activé ! Connectez-vous.", "success")
                    return redirect(url_for('login_patient'))
                except sqlite3.IntegrityError:
                    flash("Ce compte existe déjà.", "warning")
        conn.close()
    return render_template('register.html')

# --- ROUTE PROFIL (UNIFIÉE) ---
@app.route('/profile', methods=['GET', 'POST'])
def edit_profile():
    if 'user_id' not in session: 
        return redirect(url_for('home'))
    
    conn = get_db_connection()
    user_id = session['user_id']
    
    if request.method == 'POST':
        nom = request.form.get('nom').upper()
        prenom = request.form.get('prenom')
        telephone = request.form.get('telephone')
        adresse = request.form.get('adresse')
        password = request.form.get('password')

        conn.execute("""
            UPDATE users 
            SET nom = ?, prenom = ?, telephone = ?, adresse = ? 
            WHERE id = ?
        """, (nom, prenom, telephone, adresse, user_id))

        user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        
        if user['role'] == 'patient':
            conn.execute("""
                UPDATE patients 
                SET nom = ?, prenom = ?, telephone = ?, adresse = ? 
                WHERE email = ?
            """, (nom, prenom, telephone, adresse, user['email']))

        if password:
            valid, msg = check_password_complexity(password)
            if not valid:
                flash(msg, 'danger')
                conn.close()
                return redirect(url_for('edit_profile'))
            else:
                salt, h_pwd = hash_password(password)
                conn.execute("UPDATE users SET salt = ?, hash = ? WHERE id = ?", (salt, h_pwd, user_id))
                flash("Mot de passe modifié avec succès.", "success")

        conn.commit()
        session['nom'] = nom
        
        flash("Profil mis à jour avec succès.", "success")
        return redirect(url_for('edit_profile'))

    user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    conn.close()
    return render_template('profile.html', user=user)

if __name__ == '__main__':
    init_db()
    app.run(debug=True)