# QuickSend LAN

Application Python de partage de fichiers sur un réseau local. QuickSend propose
des transferts directs en **UDP** et un espace partagé centralisé : les fichiers
déposés dans cet espace sont stockés sur le serveur, consultables par les autres
appareils du LAN et conservés pendant 30 jours.

## Démarrage rapide (nouveau collaborateur)

**Windows :** double-cliquez sur `run.bat`. Le script vérifie Python, installe les
dépendances si besoin et lance l'application.

Pour héberger l’espace partagé sur un PC Windows du réseau, démarrez aussi
`run-server.bat` sur ce PC.

**Linux / macOS :**

```bash
chmod +x run.sh
./run.sh
```

**Manuel :**

```powershell
git clone https://github.com/tatsinkamkakobrillant-dev/QuickSend-LAN.git
cd QuickSend-LAN
python -m pip install -r requirements.txt
python main.py
```

Python 3.10 ou plus est nécessaire. Sous Linux, installez aussi Tkinter
(`sudo apt install python3-tk` sur Debian/Ubuntu). Si le port 5000 est déjà
occupé, QuickSend choisit automatiquement un port voisin et l'annonce sur le
réseau.

## 1. Présentation du projet

QuickSend LAN facilite le transfert de fichiers entre plusieurs ordinateurs
connectés au même réseau local (Wi-Fi ou Ethernet), sans connexion Internet
obligatoire. Chaque machine peut à la fois envoyer et recevoir des fichiers via
une interface graphique simple ou en ligne de commande.

## 2. Objectifs

- Faciliter le partage de fichiers sur un réseau local.
- Permettre l'envoi et la réception de fichiers.
- Simplifier les échanges grâce à une interface graphique.
- Suivre la progression des transferts.
- Conserver l'historique des opérations.
- Gérer les erreurs et les interruptions.

## 3. Fonctionnalités

- Envoi/réception de fichiers de toute taille (découpe en paquets de 1200 octets).
- Détection des appareils QuickSend sur **tous les réseaux locaux** (broadcast de chaque carte WiFi/Ethernet + loopback).
- Scan des machines joignables du WiFi (ping parallèle) avec distinction « QuickSend » / « Autre appareil ».
- Reprise automatique sur perte de paquets (ACK par paquet + retransmission).
- Écriture atomique : fichier temporaire puis renommage après confirmation.
- Gestion des noms de fichiers en doublon (`rapport (1).pdf`, etc.).
- Barre de progression et validation de la taille des fichiers reçus.
- Historique des transferts dans `quicksend.db` (SQLite).
- La même base est utilisée par l'interface et la ligne de commande : à la
  racine du projet, ou à côté de l'exécutable en version compilée.
- Dépôt central sur un PC du LAN : recherche, téléchargement et expiration automatique après 30 jours.
- Interface graphique CustomTkinter et mode ligne de commande.

## 4. Technologies utilisées

| Technologie | Utilisation |
|---|---|
| Python | Langage de programmation |
| UDP / Sockets | Communication réseau |
| CustomTkinter | Interface graphique |
| SQLite | Base de données et historique |
| Git / GitHub | Gestion de versions et hébergement |
| Visual Studio Code | Environnement de développement |

## 5. Architecture

Par défaut, les fichiers sont envoyés au serveur central en HTTP sur TCP. Le
serveur conserve les octets sur disque et les métadonnées (nom, taille, dates
d’ajout et d’expiration) dans SQLite; les autres utilisateurs du LAN peuvent
ensuite les rechercher et les télécharger. Un mode privé UDP reste disponible
pour envoyer directement un fichier à un appareil QuickSend sans l’archiver.

Il existe deux bases SQLite distinctes : `quicksend.db` conserve l’historique
local des transferts de l’application; `repository.sqlite3`, dans le stockage du
serveur, indexe les fichiers de l’espace partagé. Les octets de ces derniers
sont conservés séparément dans le sous-dossier `files`.

## 6. Installation

```powershell
python -m pip install -r requirements.txt
```

Aucune dépendance externe n'est nécessaire pour le serveur ou le mode ligne de
commande. CustomTkinter et Pillow sont installés avec `requirements.txt` pour
l'interface graphique.

## 7. Utilisation

### Démarrer le serveur de fichiers partagé

Sur le PC qui hébergera les fichiers, lancez :

```powershell
python main.py --mode server
```

Sous Windows, `run-server.bat` lance la même commande. Le serveur stocke les
fichiers et sa base SQLite dans `~/QuickSend-Shared` par défaut, écoute sur le
port TCP 8765 et supprime automatiquement les fichiers après 30 jours. Chaque
fichier peut peser jusqu’à 2 Gio. Une sauvegarde complète est créée au démarrage
puis toutes les 24 heures dans `~/QuickSend-Backups`; les 7 dernières copies
sont conservées. Pour changer les dossiers, le port ou la durée :

```powershell
python main.py --mode server --server-port 8765 --storage-dir "D:\QuickSend-Shared" --backup-dir "C:\QuickSend-Backups" --retention-days 30
```

Le dossier de sauvegarde doit être distinct du stockage principal. Par défaut,
les deux dossiers sont sur le même disque C: : cela aide en cas de suppression
accidentelle, mais ne protège pas contre une panne de ce disque.

Pour placer les sauvegardes sur un autre disque, connectez-le avant de démarrer
le serveur et indiquez son dossier, par exemple :

```powershell
python main.py --mode server --backup-dir "E:\QuickSend-Backups"
```

Le dossier de stockage principal reste `~/QuickSend-Shared`; seul celui des
sauvegardes change. Gardez le disque externe disponible pendant l’exécution du
serveur.

Pour restaurer une sauvegarde, arrêtez le serveur et choisissez une destination
absente ou vide. Repérez le nom d’un snapshot avec
`Get-ChildItem "$env:USERPROFILE\QuickSend-Backups"` :

```powershell
python main.py --mode server --storage-dir "C:\QuickSend-Restored" --restore-backup "$env:USERPROFILE\QuickSend-Backups\backup-YYYYMMDDTHHMMSSffffffZ"
```

Le serveur vérifie l’intégrité SQLite et la présence de chaque fichier avant la
restauration. Il crée ensuite une nouvelle sauvegarde avant d’accepter les clients.
Les fichiers utilisent des liens physiques dans les snapshots lorsque le système
de fichiers le permet; sinon, des copies complètes sont faites.

Autorisez le port TCP 8765 dans le pare-feu Windows uniquement sur les réseaux
privés. L’accès ne demande pas de compte : tous les appareils autorisés sur le
LAN peuvent déposer, rechercher et télécharger des fichiers. Le serveur HTTP
n’effectue pas de chiffrement TLS. N’exposez pas ce port sur Internet et
utilisez uniquement un réseau de confiance.

Dans l’application des autres PC, configurez l’adresse du serveur (par exemple
`http://192.168.1.10:8765`) dans **Espace partagé** ou dans la page **Envoyer**.
La page **Envoyer** dépose les fichiers directement au serveur TCP par défaut;
les autres utilisateurs les retrouvent ensuite dans **Espace partagé**.
Désactivez **Utiliser le serveur TCP** pour afficher les destinataires et faire
un transfert privé UDP, non conservé sur le serveur. Les fichiers transférés
avant cette intégration ne sont pas importés automatiquement.

Pour une description détaillée des parcours, des bases de données, des
sauvegardes et du test à effectuer entre deux ordinateurs, consultez
[le guide du comportement de l’application](docs/COMPORTEMENT_APPLICATION.md).

### Vérification sur deux ordinateurs

Les tests automatisés valident le serveur localement, mais ne remplacent pas un
essai avec deux appareils physiques. Pour le vérifier :

1. Démarrez le serveur sur le premier PC et notez l’adresse `http://IP:8765`
   affichée dans sa console.
2. Autorisez le port TCP 8765 sur le profil privé du pare-feu du PC serveur et
   vérifiez que les deux appareils sont sur le même réseau.
3. Sur le second PC, ouvrez **Espace partagé**, saisissez l’adresse, puis cliquez
   sur **Actualiser**.
4. Déposez un fichier de test non sensible depuis **Envoyer** ou **Espace
   partagé**.
5. Recherchez-le et téléchargez-le depuis l’autre PC.
6. Redémarrez le serveur, actualisez l’espace partagé et vérifiez que le fichier
   est toujours présent.

### Interface graphique

```powershell
python main.py
```

Le récepteur UDP démarre automatiquement sur le port 5000 pour le mode privé.
La sauvegarde centrale requiert que le serveur TCP soit démarré et joignable
sur le LAN.

⚠️ L'onglet **Appareils** affiche toutes les machines joignables du WiFi. Celles
marquées « Prêt à recevoir » exécutent QuickSend : ce sont les seules auxquelles
un fichier peut être envoyé. Une machine « Autre appareil » est visible sur le
réseau mais n'a pas QuickSend lancé. Pour qu'elle apparaisse dans la liste
d'envoi, installez/lancez QuickSend dessus.

Le scan utilise le broadcast de chaque interface réseau puis un ping parallèle
du /24 local. Si certaines machines ne répondent pas, vérifiez leur pare-feu
(le ping ICMP doit être autorisé).

### Ligne de commande

Sur l'ordinateur qui reçoit :

```powershell
python main.py --mode receive --port 5000
```

Sur l'ordinateur qui envoie :

```powershell
python main.py --mode send --file C:\chemin\fichier.zip --to 192.168.1.10 --port 5000
```

Rechercher les appareils :

```powershell
python main.py --mode discover --discover-timeout 2
```

Options utiles : `--folder` (dossier de réception), `--db` (base SQLite),
`--name` (nom annoncé sur le réseau).

## 8. Protocole UDP (port 5000 par défaut)

Format d'un datagramme :

| Champ | Taille | Description |
|---|---|---|
| magic/version | 5 octets | `QSND` + version 1 |
| type | 1 octet | OFFER, ACCEPT, DATA, ACK, RESULT, DISCOVER... |
| session | 16 octets | identifiant unique du transfert |
| seq | 4 octets | numéro du morceau (0 pour le contrôle) |
| length | 4 octets | taille de la charge utile |
| payload | variable | métadonnées JSON ou morceau de fichier |

1. L'expéditeur envoie `OFFER` (nom, taille, taille des paquets).
2. Le récepteur répond `ACCEPT` avec son port de travail dédié.
3. Chaque `DATA` est écrit à sa position dans un fichier temporaire puis accusé
   par `ACK`. Un paquet perdu est renvoyé après un délai d'attente.
4. Le récepteur valide la taille, renomme le fichier et renvoie `RESULT`.

## 9. Tests

Les tests d'intégration tournent en local, sans matériel réseau supplémentaire :

```powershell
python -m unittest discover -s tests -v
```

Ils couvrent les petits et gros fichiers binaires, le fichier vide, les doublons
de noms, la découverte d'appareils, la progression, les transferts simultanés et
la retransmission après perte d'un datagramme. Le dépôt partagé est testé pour le
dépôt TCP, la recherche, le téléchargement, la persistance SQLite, les sauvegardes
planifiées, la restauration et la purge des fichiers expirés. Ces tests utilisent
la boucle locale; ils ne vérifient pas le pare-feu ni la connectivité Wi-Fi entre
deux ordinateurs.

## 10. Organisation de l'équipe

| Membre | Responsabilité |
|---|---|
| Etoundi | Backend et communication réseau |
| Kako | Frontend et interface graphique |
| Michelle | Base de données et historique |

## 11. Organisation du dépôt Git

| Branche | Description |
|---|---|
| `main` | Version stable du projet |
| `dev` | Intégration des développements |
| `feature` | Développement du backend et intégration |
| `frontend` | Interface graphique |

Les fonctionnalités sont développées sur leurs branches puis proposées à `dev`
via des pull requests.

## 12. État du projet

Projet académique : dépôt central HTTP/TCP avec recherche, sauvegarde et
restauration locales; transfert privé UDP facultatif et historique SQLite. Le
test réel sur deux appareils et la vérification d’une sauvegarde hors du disque
principal restent à effectuer sur l’installation cible.

## 13. Environnement de développement

- Système d'exploitation : Windows
- Éditeur : Visual Studio Code
- Gestion du code source : Git et GitHub

## 14. Créer l'exécutable Windows

**Windows :** double-cliquez sur `build.bat`.

**Manuel :**

```powershell
python -m pip install pyinstaller
python -m PyInstaller --noconfirm --clean --onefile --windowed --name QuickSend-LAN --hidden-import frontend.windows.main_window --hidden-import customtkinter main.py
```

L'exécutable est généré dans `dist\QuickSend-LAN.exe`. Il peut être copié seul
sur un autre Windows 64 bits : Python n'est pas nécessaire sur la machine cible.
