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
# 👇 REMPLACE CECI PAR TES INFOS 👇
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
    if salt is None: salt = os.urandom(16).hex()
    pwd_hash = hashlib.sha256((salt + password).encode('utf-8')).hexdigest()
    return salt, pwd_hash

def check_password_complexity(password):
    if len(password) < 8: return False, "8 caractères minimum."
    if not re.search(r"[a-z]", password): return False, "Manque une minuscule."
    if not re.search(r"[A-Z]", password): return False, "Manque une MAJUSCULE."
    if not re.search(r"\d", password): return False, "Manque un chiffre."
    return True, ""

def login_required(role_required=None):
    if 'user_id' not in session: return False
    if role_required and session.get('role') != role_required: return False
    return True

def clean_phone_for_whatsapp(phone):
    if not phone: return ""
    return re.sub(r'\D', '', phone)

app.jinja_env.globals.update(clean_phone=clean_phone_for_whatsapp)

# --- ROUTES ---

@app.route('/')
def home():
    if 'user_id' in session:
        role = session['role']
        if role == 'superadmin': return redirect(url_for('super_admin'))
        if role == 'admin': return redirect(url_for('dashboard'))
        if role == 'patient': return redirect(url_for('patient_home'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        conn = get_db_connection()
        user = conn.execute('SELECT * FROM users WHERE email = ?', (email,)).fetchone()
        conn.close()

        if user:
            salt = user['salt']
            _, check = hash_password(password, salt)
            if check == user['hash']:
                session['user_id'] = user['id']
                session['role'] = user['role']
                session['nom'] = user['nom']
                session['email'] = user['email'] # Important pour la prise de RDV
                flash('Connexion réussie !', 'success')
                return redirect(url_for('home'))
        flash('Email ou mot de passe incorrect.', 'danger')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('Vous êtes déconnecté.', 'info')
    return redirect(url_for('login'))

# --- SUPER ADMIN ---
@app.route('/super_admin', methods=['GET', 'POST'])
def super_admin():
    if not login_required('superadmin'): return redirect(url_for('login'))
    conn = get_db_connection()
    if request.method == 'POST':
        try:
            nom = request.form['nom'].upper()
            prenom = request.form['prenom']
            email = request.form['email']
            tel = request.form['telephone']
            adresse = request.form['adresse']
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

# --- ADMIN DASHBOARD ---
@app.route('/dashboard', methods=['GET', 'POST'])
def dashboard():
    if not login_required('admin'): return redirect(url_for('login'))
    
    conn = get_db_connection()
    
    # Ajout d'un Contact
    if request.method == 'POST' and 'add_contact' in request.form:
        try:
            conn.execute(
                """INSERT INTO patients 
                   (categorie, nom, prenom, fonction, email, telephone, adresse, rdv) 
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (request.form['categorie'], request.form['nom'].upper(), request.form['prenom'], 
                 request.form['fonction'], request.form['email'], request.form['telephone'], 
                 request.form['adresse'], "")
            )
            conn.commit()
            flash('Contact ajouté avec succès.', 'success')
        except sqlite3.IntegrityError:
            flash('Un contact existe déjà avec cet email.', 'danger')

    # Recherche
    search = request.args.get('search', '')
    if search:
        patients = conn.execute("SELECT * FROM patients WHERE nom LIKE ? OR email LIKE ? OR categorie LIKE ?", 
                                (f'%{search}%', f'%{search}%', f'%{search}%')).fetchall()
    else:
        patients = conn.execute("SELECT * FROM patients").fetchall()
        
    conn.close()
    return render_template('dashboard.html', patients=patients)

# --- EDIT CONTACT ---
@app.route('/edit_contact/<int:id>', methods=['GET', 'POST'])
def edit_contact(id):
    if not login_required('admin'): return redirect(url_for('login'))
    
    conn = get_db_connection()
    contact = conn.execute("SELECT * FROM patients WHERE id = ?", (id,)).fetchone()
    
    if request.method == 'POST':
        conn.execute("""
            UPDATE patients 
            SET categorie=?, nom=?, prenom=?, fonction=?, telephone=?, adresse=?, rdv=?
            WHERE id=?
        """, (
            request.form['categorie'], request.form['nom'].upper(), request.form['prenom'],
            request.form['fonction'], request.form['telephone'], request.form['adresse'],
            request.form['rdv'], id
        ))
        conn.commit()
        conn.close()
        flash("Informations modifiées avec succès.", "success")
        return redirect(url_for('dashboard'))
    
    conn.close()
    return render_template('edit_contact.html', contact=contact)

# --- SEND EMAIL ---
@app.route('/send_email/<email_patient>', methods=['GET', 'POST'])
def send_email_route(email_patient):
    if not login_required('admin'): return redirect(url_for('login'))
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

# --- NOUVELLE ROUTE : RENDEZ-VOUS (Appointment) ---
@app.route('/appointment', methods=['GET', 'POST'])
def appointment():
    if not login_required('patient'): return redirect(url_for('login'))
    
    conn = get_db_connection()
    creneaux_disponibles = []
    date_choisie = ""
    # Date du jour pour empêcher de réserver dans le passé
    date_today = datetime.now().strftime('%Y-%m-%d')
    
    # Horaires possibles
    horaires_base = ["09:00", "09:30", "10:00", "10:30", "11:00", "11:30", 
                     "14:00", "14:30", "15:00", "15:30", "16:00", "16:30", "17:00"]

    if request.method == 'POST':
        # CAS 1 : L'utilisateur a choisi une date, on calcule les dispo
        if 'check_date' in request.form:
            date_choisie = request.form['date']
            # On cherche les heures déjà prises
            rdv_pris = conn.execute("SELECT heure_rdv FROM rendez_vous WHERE date_rdv = ?", (date_choisie,)).fetchall()
            heures_prises = [row['heure_rdv'] for row in rdv_pris]
            
            for h in horaires_base:
                etat = 'libre' if h not in heures_prises else 'occupe'
                creneaux_disponibles.append({'heure': h, 'etat': etat})

        # CAS 2 : L'utilisateur a cliqué sur un horaire (vert)
        elif 'book_slot' in request.form:
            date_finale = request.form['date_hidden']
            heure_finale = request.form['heure_hidden']
            email_patient = session['email']
            
            # 1. On sauvegarde le RDV
            conn.execute("INSERT INTO rendez_vous (email_patient, date_rdv, heure_rdv) VALUES (?, ?, ?)",
                         (email_patient, date_finale, heure_finale))
            
            # 2. On met à jour la fiche patient (pour que l'admin le voie facilement)
            conn.execute("UPDATE patients SET rdv = ? WHERE email = ?", 
                         (f"{date_finale} à {heure_finale}", email_patient))
            
            conn.commit()
            flash(f"✅ Rendez-vous confirmé pour le {date_finale} à {heure_finale}", "success")
            conn.close()
            return redirect(url_for('patient_home'))

    conn.close()
    return render_template('appointment.html', creneaux=creneaux_disponibles, date_choisie=date_choisie, date_today=date_today)

# --- PATIENT HOME (Modifié pour afficher le RDV) ---
@app.route('/patient')
def patient_home():
    if not login_required('patient'): return redirect(url_for('login'))
    conn = get_db_connection()
    user = conn.execute("SELECT * FROM users WHERE id = ?", (session['user_id'],)).fetchone()
    
    # On cherche le dernier RDV du patient
    rdv = conn.execute("SELECT * FROM rendez_vous WHERE email_patient = ? ORDER BY date_rdv DESC LIMIT 1", (user['email'],)).fetchone()
    
    conn.close()
    return render_template('patient.html', user=user, rdv=rdv)

# --- REGISTER ---
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        email = request.form['email']
        mdp = request.form['password']
        conn = get_db_connection()
        dossier = conn.execute("SELECT * FROM patients WHERE email = ?", (email,)).fetchone()
        
        if not dossier:
            flash("Aucun dossier trouvé.", "danger")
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
                    flash("Compte activé !", "success")
                    return redirect(url_for('login'))
                except sqlite3.IntegrityError:
                    flash("Compte déjà activé.", "warning")
        conn.close()
    return render_template('register.html')

# --- PROFILE ---
@app.route('/profile', methods=['GET', 'POST'])
def edit_profile():
    if 'user_id' not in session: return redirect(url_for('login'))
    conn = get_db_connection()
    if request.method == 'POST':
        user_id = session['user_id']
        conn.execute("UPDATE users SET adresse = ?, telephone = ? WHERE id = ?", 
                     (request.form['adresse'], request.form['telephone'], user_id))
        
        user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if user['role'] == 'patient':
            conn.execute("UPDATE patients SET telephone = ?, adresse = ? WHERE email = ?", 
                         (request.form['telephone'], request.form['adresse'], user['email']))

        if request.form.get('password'):
            valid, msg = check_password_complexity(request.form['password'])
            if valid:
                salt, h_pwd = hash_password(request.form['password'])
                conn.execute("UPDATE users SET salt = ?, hash = ? WHERE id = ?", (salt, h_pwd, user_id))
        conn.commit()
        flash("Profil mis à jour.", "success")
        return redirect(url_for('home'))

    user = conn.execute("SELECT * FROM users WHERE id = ?", (session['user_id'],)).fetchone()
    conn.close()
    return render_template('profile.html', user=user)

if __name__ == '__main__':
    app.run(debug=True)