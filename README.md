# Gmail OTP

Quand tu reçois un **code de vérification** par mail sur Gmail, une petite fenêtre l'affiche sur ton ordinateur. Clique sur **Copier**, puis colle le code où tu en as besoin.

Avant de commencer, demande la **clé d'application** à la personne qui t'a envoyé ce lien.

---

## 1. Installer Python

Choisis ton ordinateur :

### Windows

1. Ouvre ce lien et clique sur le gros bouton jaune **Download Python** : https://www.python.org/downloads/
2. Lance le fichier téléchargé.
3. **Coche la case « Add python.exe to PATH »** en bas de la fenêtre, puis clique sur **Install Now**.

### Mac

1. Ouvre ce lien et clique sur le gros bouton jaune **Download Python** : https://www.python.org/downloads/
2. Lance le fichier téléchargé et clique sur **Continuer** jusqu'à la fin.
3. À la fin, une fenêtre de dossier s'ouvre : **double-clique sur « Install Certificates.command »**.

### Linux (Ubuntu, Debian…)

Python est déjà installé. Ouvre un terminal (**Ctrl + Alt + T**), colle cette commande, puis appuie sur **Entrée** et tape ton mot de passe si on te le demande :

```
sudo apt install -y python3-tk
```

---

## 2. Installer Gmail OTP

Ouvre un terminal :

- **Windows** : appuie sur la touche **Windows**, tape `PowerShell`, puis appuie sur **Entrée**.
- **Mac** : appuie sur **Cmd + Espace**, tape `Terminal`, puis appuie sur **Entrée**.
- **Linux** : appuie sur **Ctrl + Alt + T**.

Copie la commande de ton ordinateur, colle-la dans le terminal, puis appuie sur **Entrée**.

**Windows :**

```
iwr https://raw.githubusercontent.com/mimine9411/gmail-otp/main/gmail_otp.py -OutFile gmail_otp.py; python gmail_otp.py
```

**Mac et Linux :**

```
curl -fsSL -o gmail_otp.py https://raw.githubusercontent.com/mimine9411/gmail-otp/main/gmail_otp.py && python3 gmail_otp.py
```

---

## 3. Se connecter

1. Une fenêtre s'ouvre : **colle la clé d'application**, puis clique sur **OK**.
2. Une page Google s'ouvre dans ton navigateur. **Choisis ton compte Gmail.**
3. Google affiche « Google n'a pas validé cette application » : clique sur **Paramètres avancés**, puis sur **Accéder à Gmail OTP**.
4. Clique sur **Continuer** pour autoriser la lecture de tes mails.
5. La page affiche « C'est bon ! » : **c'est terminé**. Tu peux fermer le navigateur et le terminal.

Gmail OTP démarrera tout seul à chaque allumage de l'ordinateur.

---

## Tester

Envoie-toi un mail avec le sujet `Votre code de vérification` et le texte `Votre code est 482913.`

Quelques secondes après, une fenêtre affiche **482913**.

---

## Questions

**Est-ce que quelqu'un d'autre peut lire mes mails ?**
Non. Gmail OTP lit tes mails uniquement sur ton ordinateur, en lecture seule. Il n'envoie rien à personne. Voir les [règles de confidentialité](https://mimine9411.github.io/gmail-otp/privacy.html).

**Une fenêtre dit « L'accès à Gmail a expiré ».**
Clique sur **Se reconnecter**, puis refais l'étape 3.

**Désinstaller**

Colle cette commande dans un terminal, puis appuie sur **Entrée**.

Windows :

```
python $HOME\.gmail-otp\gmail_otp.py --uninstall
```

Mac et Linux :

```
python3 ~/.gmail-otp/gmail_otp.py --uninstall
```

Pour retirer aussi l'accès Gmail : https://myaccount.google.com/permissions → **Gmail OTP** → **Supprimer l'accès**.
