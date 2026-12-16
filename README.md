# Gmail OTP

Quand tu reçois un **code de vérification** par mail sur Gmail, une **notification** l'affiche sur ton ordinateur :

- **Windows et Mac** : le code est **déjà copié**, colle-le directement.
- **Linux** : clique sur la notification pour copier le code.

Il n'y a rien d'autre à installer : un seul fichier à télécharger.

> **Avant de commencer :** demande le **mot de passe Gmail OTP** à la personne qui t'a envoyé ce lien.

---

## Windows

**1. Télécharger**

Clique ici : **[Télécharger Gmail OTP pour Windows](https://github.com/mimine9411/gmail-otp/releases/latest/download/Gmail-OTP-Windows.exe)**

**2. Ouvrir**

1. Ouvre ton dossier **Téléchargements**.
2. Double-clique sur **Gmail-OTP-Windows**.
3. Une fenêtre bleue « Windows a protégé votre ordinateur » s'affiche. C'est normal.
   - Clique sur **Informations complémentaires**.
   - Puis clique sur **Exécuter quand même**.

**3. Se connecter**

Va directement à la section [Se connecter](#se-connecter-tous-les-ordinateurs).

---

## Mac

**1. Télécharger**

Clique ici : **[Télécharger Gmail OTP pour Mac](https://github.com/mimine9411/gmail-otp/releases/latest/download/Gmail-OTP-Mac.zip)**

**2. Ouvrir**

1. Ouvre ton dossier **Téléchargements**.
2. Double-clique sur **Gmail-OTP-Mac.zip**. Un fichier **Gmail-OTP** apparaît.
3. Double-clique sur **Gmail-OTP**. Le Mac affiche « Gmail-OTP ne peut pas être ouvert ». C'est normal : clique sur **OK** (ou **Terminé**).
4. Ouvre le menu **Pomme**, puis **Réglages système**, puis **Confidentialité et sécurité**.
5. Descends tout en bas. À côté de « Gmail-OTP a été bloqué », clique sur **Ouvrir quand même**.
6. Clique encore sur **Ouvrir quand même**, puis tape le mot de passe de ton Mac.

**3. Se connecter**

Va directement à la section [Se connecter](#se-connecter-tous-les-ordinateurs).

---

## Linux

**1. Télécharger et ouvrir**

1. Ouvre un terminal : appuie sur **Ctrl + Alt + T**.
2. Copie cette commande, colle-la dans le terminal (**Ctrl + Maj + V**), puis appuie sur **Entrée** :

```
curl -fsSL -o ~/Gmail-OTP https://github.com/mimine9411/gmail-otp/releases/latest/download/Gmail-OTP-Linux && chmod +x ~/Gmail-OTP && ~/Gmail-OTP
```

**2. Se connecter**

Va directement à la section [Se connecter](#se-connecter-tous-les-ordinateurs).

---

## Se connecter (tous les ordinateurs)

1. Une fenêtre **Gmail OTP** s'ouvre et demande un mot de passe.
   - **Tape le mot de passe Gmail OTP** que l'on t'a donné.
   - Clique sur **OK**.
2. Ton navigateur ouvre une page **Google**.
   - Choisis **ton compte Gmail**.
3. Google affiche « **Google n'a pas validé cette application** ». C'est normal.
   - Clique sur **Paramètres avancés** (en bas à gauche).
   - Puis clique sur **Accéder à Gmail OTP (non sécurisé)**.
4. Google demande l'autorisation de lire tes mails.
   - Clique sur **Continuer**.
5. La page affiche « **C'est bon ! Tu peux fermer cet onglet.** »
   - Ferme l'onglet.
6. Une fenêtre affiche « **C'est installé !** »
   - Clique sur **OK**.

**C'est fini.** Gmail OTP tourne en arrière-plan et démarrera tout seul à chaque allumage de l'ordinateur. Tu peux supprimer le fichier téléchargé.

---

## Tester

1. Envoie-toi un mail à ta propre adresse Gmail :
   - Sujet : `Votre code de vérification`
   - Texte : `Votre code est 482913.`
2. Quelques secondes après, une notification affiche **Code : 482913**.
3. Colle le code avec **Ctrl + V** (ou **Cmd + V** sur Mac). Sur Linux, clique d'abord sur la notification.

---

## Questions

**Est-ce que quelqu'un d'autre peut lire mes mails ?**
Non. Gmail OTP lit tes mails uniquement sur ton ordinateur, en lecture seule, et n'envoie rien à personne. Voir les [règles de confidentialité](https://mimine9411.github.io/gmail-otp/privacy.html).

**Une fenêtre dit « L'accès à Gmail a expiré ».**
Clique sur **Se reconnecter**, puis refais la section [Se connecter](#se-connecter-tous-les-ordinateurs) à partir de l'étape 2.

**Mettre à jour Gmail OTP**
Retélécharge le fichier et ouvre-le, comme la première fois. Pas besoin de te reconnecter.

**Je ne reçois plus rien.**
Redémarre l'ordinateur. Si ça ne marche toujours pas, retélécharge le fichier et ouvre-le à nouveau.

**Désinstaller**

- **Windows** : appuie sur **Windows + R**, colle cette ligne, puis appuie sur **Entrée** :

  ```
  %USERPROFILE%\.gmail-otp\Gmail-OTP.exe --uninstall
  ```

- **Mac** : ouvre **Terminal** (Cmd + Espace, tape `Terminal`), colle cette ligne, puis appuie sur **Entrée** :

  ```
  ~/.gmail-otp/Gmail-OTP.app/Contents/MacOS/Gmail-OTP --uninstall
  ```

- **Linux** : dans un terminal, colle cette ligne, puis appuie sur **Entrée** :

  ```
  ~/.gmail-otp/Gmail-OTP --uninstall
  ```

Puis redémarre l'ordinateur.

Pour retirer aussi l'accès à Gmail : ouvre https://myaccount.google.com/permissions, clique sur **Gmail OTP**, puis sur **Supprimer l'accès**.
