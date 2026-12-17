# Comportement concret de QuickSend LAN

Ce guide décrit ce que font les écrans et où vont les données lors d’un transfert.
Le mode central TCP est destiné à conserver les documents pour que les autres
appareils du réseau local puissent les retrouver. Le mode privé UDP envoie un
fichier directement à un autre appareil QuickSend, sans l’ajouter à cet espace.

## Les deux bases de données

QuickSend utilise deux bases SQLite qui n’ont pas le même rôle :

| Fichier | Emplacement par défaut | Contenu |
|---|---|---|
| `quicksend.db` | Racine du projet en mode Python; à côté de l’exécutable en version compilée | Historique local des transferts : notamment nom, sens, correspondant, état et date |
| `repository.sqlite3` | `%USERPROFILE%\QuickSend-Shared` sur le PC serveur | Index des fichiers partagés : identifiant, nom, taille, date de dépôt et date d’expiration |

Les octets des fichiers partagés ne sont pas stockés dans SQLite. Ils se trouvent
dans `%USERPROFILE%\QuickSend-Shared\files`, avec un nom interne généré par
l’application. Le nom original et les informations nécessaires à la recherche
sont conservés dans `repository.sqlite3`.

L’adresse du dépôt saisie dans l’application est conservée séparément dans
`%USERPROFILE%\.quicksend-lan\repository.json` sur chaque PC client.

## Parcours recommandé : dépôt central TCP

### 1. Démarrer le PC serveur

Sur le PC qui doit conserver les fichiers, ouvre PowerShell à la racine du projet
et lance :

```powershell
python main.py --mode server
```

Sous Windows, `run-server.bat` démarre le même mode. Le serveur écoute en HTTP
sur TCP, par défaut sur le port `8765`, et affiche son adresse, par exemple
`http://192.168.1.10:8765`. La fenêtre doit rester ouverte et le PC doit rester
allumé pour que le dépôt soit accessible.

Le pare-feu Windows doit autoriser les connexions entrantes TCP sur le port 8765
pour le profil **Privé**. Le réseau doit permettre aux appareils de communiquer
entre eux; certains réseaux Wi-Fi invités isolent leurs clients.

### 2. Déposer depuis un client

Sur un autre PC, démarre QuickSend avec `python main.py` ou `run.bat`. Dans
**Envoyer un fichier** :

1. Ajoute le ou les fichiers à déposer.
2. Laisse **Utiliser le serveur TCP** activé.
3. Saisis l’adresse affichée par le PC serveur.
4. Clique sur **Déposer sur le serveur**.

Le serveur reçoit le contenu, le conserve sur disque et ajoute ses métadonnées
dans `repository.sqlite3`. La limite actuelle est de 2 Gio par fichier. Un
téléversement incomplet n’est pas publié comme fichier disponible.

### 3. Retrouver et télécharger

Sur n’importe quel client du même LAN, ouvre **Espace partagé**, renseigne
l’adresse du serveur, puis clique sur **Actualiser**. Cette adresse est mémorisée
sur le client. La liste affiche les fichiers disponibles; la recherche filtre
sur leur nom. Chaque ligne affiche aussi la taille et la date d’expiration.

Clique sur **Télécharger**, choisis l’emplacement local et attends la confirmation.
Le téléchargement est d’abord écrit dans un fichier temporaire, puis déplacé vers
le nom choisi une fois sa taille vérifiée.

Le serveur conserve les fichiers 30 jours par défaut. Les fichiers expirés sont
retirés du stockage et de l’index; les anciens transferts UDP ne sont pas importés
dans cet espace.

## Parcours alternatif : transfert privé UDP

Dans **Envoyer un fichier**, désactive **Utiliser le serveur TCP**. L’application
affiche alors les appareils QuickSend disponibles. Choisis le destinataire, puis
lance l’envoi.

Le destinataire doit avoir QuickSend en fonctionnement et son récepteur UDP actif
(port 5000 par défaut). Le fichier est enregistré dans son dossier de réception,
par défaut `Téléchargements\QuickSend`. Ce parcours ne dépose rien dans l’espace
partagé et ne permet pas aux autres utilisateurs de retrouver le fichier via la
recherche centrale.

## Sauvegardes et restauration

Par défaut, le serveur crée une sauvegarde au démarrage puis toutes les 24 heures,
et conserve les sept snapshots les plus récents dans
`%USERPROFILE%\QuickSend-Backups`. Chaque snapshot contient la base centrale et
les fichiers associés. Le serveur utilise des liens physiques lorsque possible,
sinon il copie les fichiers.

Pour protéger les données contre une panne du disque C:, connecte un disque
externe et démarre le serveur avec un dossier de sauvegarde sur ce disque :

```powershell
python main.py --mode server --backup-dir "E:\QuickSend-Backups"
```

Il faut que le disque externe soit présent et accessible. Une sauvegarde sur C:
ne protège pas contre la panne physique de C:.

Pour restaurer, arrête le serveur, choisis une destination de stockage absente ou
vide, puis indique le snapshot :

```powershell
python main.py --mode server --storage-dir "C:\QuickSend-Restored" --restore-backup "C:\Users\Nom\QuickSend-Backups\backup-YYYYMMDDTHHMMSSffffffZ"
```

Avant de copier les données, QuickSend vérifie l’intégrité SQLite et la présence
ainsi que la taille des fichiers référencés. Ne restaure pas par-dessus un
stockage existant non vide.

## Limites et sécurité

- Il n’y a pas de compte utilisateur ni de contrôle d’accès individuel : les
  appareils pouvant joindre le serveur peuvent déposer, rechercher et télécharger.
- Le serveur utilise HTTP sans chiffrement TLS. Ne redirige pas le port vers
  Internet; utilise un réseau local de confiance.
- Le dépôt central est disponible uniquement lorsque le PC serveur et son
  processus QuickSend sont en fonctionnement.
- L’historique `quicksend.db` d’un client n’est pas une copie de sauvegarde des
  fichiers du dépôt central.

## Essai de validation sur le réseau local

Les tests automatisés couvrent les échanges client-serveur sur la boucle locale.
Pour vérifier l’installation réelle, utilise deux ordinateurs :

1. Sur le serveur, démarre QuickSend et note l’adresse IP ainsi que le port affichés.
2. Vérifie que le port TCP 8765 est autorisé sur le profil privé du pare-feu.
3. Sur le client, configure l’adresse dans **Espace partagé** et clique sur
   **Actualiser**.
4. Dépose un petit fichier de test non sensible.
5. Depuis un autre client, recherche ce nom et télécharge le fichier.
6. Compare le fichier téléchargé à l’original, puis redémarre le serveur et
   vérifie que le fichier est toujours listé.

Cet essai physique n’est pas remplaçable par les tests automatisés et doit être
effectué sur le réseau et les ordinateurs qui hébergeront réellement l’application.
