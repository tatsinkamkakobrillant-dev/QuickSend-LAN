# Documentation WireGuard - Laboratoire PNETLab existant `WireGuard_OPNsense`

**Date de préparation** : 28/11/2026  
**Environnement** : PNETLab `http://192.168.159.128` (navigateur intégré OpenCode, session active)  
**Laboratoire** : `WireGuard_OPNsense.unl` (lab existant, session ouverte)  

> **Statut d’exécution** : aucune modification destructive effectuée. Aucune configuration n’a été appliquée dans PNETLab. Aucun test n’a été exécuté dans PNETLab. Les éléments ci-dessous sont **préparés/non destructifs** et doivent être validés ou appliqués par vous dans les consoles/GUI PNETLab.

## 1. Contexte observé (non destructif)

### 1.1 Topologie réelle relevée

Relevé effectué via l’API PNETLab du lab en session (`/api/labs/session/topology`) sans modifier la topologie.

| ID | Nom | Type/template | Image | Console | État observé | RAM | Interfaces |
|---:|---|---|---|---|---|---:|---|
| 1 | OPNsense | qemu/opnsense | `OPNsense-26.7` | telnet :30040 | arrêté | 2048 Mo | `e0` → WAN (pnet0, id 1), `e1` → LAN (bridge, id 2) |
| 2 | SRV-REPORTING | qemu/linux | `linux-ubuntu-18.04-server` | VNC :30041 | arrêté | 1024 Mo | `e0` → LAN (id 2) |
| 3 | POSTE-CONSULTANT | qemu/linux | `linux-ubuntu-18.04-server` | VNC :30042 | arrêté | 1024 Mo | `e0` → WAN (id 1) |
| 4 | OPNsense | qemu/opnsense | `opnsense-25.1` | VNC :30043 | arrêté | 4096 Mo | `e0` non connecté |
| 5 | Fortinet | qemu/fortinet | `fortinet-FGT-v7.0.3build0237` | telnet :30044 | arrêté | 1024 Mo | `port1..port4` non connectés |

Réseaux : `WAN` (id 1, `pnet0/cloud`) ; `LAN` (id 2, `bridge/lan`).

### 1.2 Contrainte respectée

- Le laboratoire `WireGuard_OPNsense` est conservé.
- Aucun nœud, lien, nom, image ou paramètre de topologie n’a été modifié.
- Les nœuds N4/N5 sont laissés inchangés.

## 2. Objectif proposé

Mettre en place un VPN **WireGuard en accès distant (road-warrior)** avec :

- **Serveur WireGuard** : N1 `OPNsense` (`OPNsense-26.7`), interface WAN sur `e0`, LAN sur `e1`.
- **Client WireGuard** : N3 `POSTE-CONSULTANT` (Ubuntu 18.04 server), côté WAN, simulant un consultant distant.
- **Ressource interne à atteindre** : N2 `SRV-REPORTING` sur le LAN.

> Cette conception est une **proposition cohérente** basée sur la topologie existante. Si vous souhaitez un site-à-site (N4/N5) ou un autre adressage, il faudra adapter avant application.

## 3. Plan d’adressage proposé

| Élément | Valeur proposée | Rôle | Statut |
|---|---|---|---|
| Réseau WAN (simulation) | `192.168.100.0/24` | Réseau entre OPNsense WAN et consultant | Hypothèse à confirmer |
| OPNsense N1 - WAN (`e0`) | `192.168.100.1/24` | Passerelle WAN / endpoint WireGuard | Hypothèse |
| POSTE-CONSULTANT N3 - `e0` | `192.168.100.10/24` | Client distant | Hypothèse |
| Réseau LAN | `192.168.10.0/24` | Réseau interne | Hypothèse |
| OPNsense N1 - LAN (`e1`) | `192.168.10.1/24` | Passerelle LAN | Hypothèse |
| SRV-REPORTING N2 - `e0` | `192.168.10.20/24` | Serveur interne cible | Hypothèse |
| Réseau tunnel WireGuard | `10.10.10.0/24` | Réseau VPN | Hypothèse |
| OPNsense wg0 | `10.10.10.1/24` | IP tunnel serveur | Hypothèse |
| Consultant wg0 | `10.10.10.2/32` | IP tunnel client | Hypothèse |
| Port WireGuard | `UDP 51820` | Port d’écoute | Hypothèse |

### Flux prévu

- `POSTE-CONSULTANT (10.10.10.2)` → tunnel WireGuard → `OPNsense (10.10.10.1)` → `SRV-REPORTING (192.168.10.20)`.
- Le trafic autorisé dans AllowedIPs côté client : `10.10.10.0/24, 192.168.10.0/24` (tunnel + LAN interne). À restreindre selon besoin.

## 4. Clés et configurations préparées (à générer/appliquer)

Les valeurs ci-dessous sont des **modèles**. Les clés réelles doivent être générées sur les équipements ou via `wg genkey` si l’outil est disponible.

### 4.1 Fichiers préparés

- `vpn-site-a-site/wireguard/configs/opnsense-wireguard-notes.txt`
- `vpn-site-a-site/wireguard/configs/poste-consultant-wg0.conf`
- `vpn-site-a-site/wireguard/configs/srv-reporting-network.txt`
- `vpn-site-a-site/wireguard/configs/generate-keys.sh`

### 4.2 Génération des clés (à exécuter sur un Linux avec wireguard-tools, ou sur les nœuds)

```bash
umask 077
wg genkey | tee server_private.key | wg pubkey > server_public.key
wg genkey | tee client_private.key | wg pubkey > client_public.key
cat server_private.key server_public.key client_private.key client_public.key
```

> **Blocage** : je ne peux pas exécuter ces commandes dans les VMs PNETLab sans accès console interactif validé. Action nécessaire : ouvrez la console du nœud Linux concerné (ou fournissez-moi un accès terminal pilotable) et collez ces commandes, puis transmettez les clés publiques/privées à insérer dans les fichiers.

### 4.3 Modèle serveur OPNsense (GUI WireGuard)

Dans OPNsense (VPN > WireGuard > Local / Instances selon version) :

- **Local/Server** :
  - Name : `wg-server`
  - Public/Private key : générées par OPNsense ou importées
  - Listen port : `51820`
  - Tunnel address : `10.10.10.1/24`
  - Peers : client consultant
- **Peer client** :
  - Name : `consultant`
  - Public key : clé publique du client
  - Allowed IPs : `10.10.10.2/32`
  - Endpoint : optionnel en road-warrior (client derrière NAT)
- **Firewall** :
  - WAN : autoriser UDP 51820 vers This Firewall
  - WireGuard : autoriser trafic du tunnel vers LAN (ou règle minimale vers 192.168.10.20)
  - Activer WireGuard

> **Point de vigilance** : OPNsense 26.x et 25.x ont des interfaces WireGuard différentes (plugin os-wireguard vs WireGuard kernel/Instances). Les libellés exacts doivent être vérifiés sur l’image réelle. N’appliquez pas aveuglément.

### 4.4 Modèle client Ubuntu (`/etc/wireguard/wg0.conf`)

```ini
[Interface]
PrivateKey = <CLIENT_PRIVATE_KEY>
Address = 10.10.10.2/24
DNS = 192.168.10.1

[Peer]
PublicKey = <SERVER_PUBLIC_KEY>
Endpoint = 192.168.100.1:51820
AllowedIPs = 10.10.10.0/24, 192.168.10.0/24
PersistentKeepalive = 25
```

Commandes d’installation (Ubuntu, à confirmer selon image) :

```bash
sudo apt-get update
sudo apt-get install -y wireguard wireguard-tools
sudo cp wg0.conf /etc/wireguard/wg0.conf
sudo chmod 600 /etc/wireguard/wg0.conf
sudo wg-quick up wg0
sudo wg show
```

> **Blocage possible** : l’image `linux-ubuntu-18.04-server` dans PNETLab peut ne pas avoir accès Internet ni paquets WireGuard préinstallés. Action nécessaire : confirmez si l’image a WireGuard/apt fonctionnel, ou fournissez un dépôt local/image avec wireguard-tools. Je ne lance aucune installation sans votre autorisation explicite.

## 5. Procédure PNETLab (pas à pas)

### Phase A - Préparation non destructive (faite)
- [x] Identifier le lab existant `WireGuard_OPNsense`.
- [x] Relever nœuds, images, consoles, interfaces, réseaux.
- [x] Créer la documentation et les fichiers de configuration modèles dans le projet.

### Phase B - Vérifications à faire dans PNETLab (nécessite action utilisateur)
1. **Ouvrir les consoles** de N1, N2, N3.
2. **Relever l’adressage réel** :
   - OPNsense N1 : `Interfaces > Assignments`, IP LAN/WAN.
   - N2/N3 : `ip a`, `ip route`.
3. **Confirmer les identifiants** OPNsense (par défaut souvent `root/opnsense`, mais à confirmer sur votre image). Ne me les transmettez pas dans un canal non sécurisé ; saisissez-les vous-même si nécessaire.
4. **Confirmer la connectivité de base** : N3 peut ping l’IP WAN de N1 ; N2 peut ping la passerelle LAN de N1.

### Phase C - Configuration WireGuard (à appliquer, non faite)
1. Sur N1 OPNsense, créer instance/local WireGuard, générer/importer clés.
2. Ajouter le peer consultant avec `AllowedIPs 10.10.10.2/32`.
3. Appliquer/activer WireGuard.
4. Ajouter règles firewall WAN (UDP 51820) et WireGuard/LAN selon politique.
5. Sur N3, installer wireguard-tools si nécessaire (autorisation requise).
6. Déposer `/etc/wireguard/wg0.conf`, `wg-quick up wg0`.
7. Vérifier handshake et ping.

### Phase D - Tests (à exécuter, non faits)

| Test | Commande | Résultat attendu | Preuve à collecter |
|---|---|---|---|
| Service WireGuard OPNsense | GUI/`wg show` (si shell) | Interface wg active, port 51820 | Capture/sortie |
| Interface client | `sudo wg show` sur N3 | Peer configuré, endpoint N1 | Sortie |
| Handshake | `sudo wg show` | `latest handshake` récent | Sortie |
| Ping tunnel | `ping -c 4 10.10.10.1` depuis N3 | Réponses | Sortie |
| Ping LAN via tunnel | `ping -c 4 192.168.10.20` depuis N3 | Réponses | Sortie |
| Route | `ip route` sur N3 | Routes vers 10.10.10.0/24, 192.168.10.0/24 via wg0 | Sortie |
| Compteurs | `sudo wg show` après ping | `transfer: received/sent` augmente | Sortie |

## 6. Blocages actuels et actions nécessaires

| Blocage | Impact | Action nécessaire de votre part |
|---|---|---|
| Pas d’accès console interactif VNC/telnet pilotable de manière fiable pour saisie d’identifiants | Impossible d’appliquer/configurer dans les VMs | Ouvrez la console du nœud ciblé dans PNETLab et autorisez-moi à agir étape par étape, ou collez les commandes que je fournis |
| Adressage LAN/WAN réel inconnu | Risque de mauvaise config IP | Relevez les IP réelles sur N1/N2/N3 et transmettez-les |
| Identifiants OPNsense/Linux inconnus | Impossible de se connecter aux OS | Connectez-vous vous-même ou indiquez-moi la procédure d’accès locale autorisée |
| Disponibilité wireguard-tools sur Ubuntu 18.04 | Installation client peut échouer | Confirmez accès Internet/apt ou image pré-équipée ; autorisez installation si nécessaire |
| Différences OPNsense 26.7/25.1 GUI | Étapes GUI peuvent varier | Confirmez la version exacte visible dans OPNsense (`System > Firmware` / dashboard) |

## 7. Changements réellement effectués

### Effectués
- Lecture non destructive de la topologie PNETLab existante `WireGuard_OPNsense`.
- Création du dossier `vpn-site-a-site/wireguard/` et des fichiers de documentation/configuration modèles (voir section 8).

### Non effectués
- Aucune modification de topologie PNETLab.
- Aucun nœud démarré/arrêté/configuré.
- Aucune clé WireGuard générée sur les VMs.
- Aucun paquet installé.
- Aucun test ping/handshake exécuté.

## 8. Fichiers créés

- `vpn-site-a-site/wireguard/WireGuard-OPNsense-PNETLab.md` (ce document)
- `vpn-site-a-site/wireguard/configs/opnsense-wireguard-notes.txt`
- `vpn-site-a-site/wireguard/configs/poste-consultant-wg0.conf`
- `vpn-site-a-site/wireguard/configs/srv-reporting-network.txt`
- `vpn-site-a-site/wireguard/configs/generate-keys.sh`
- `vpn-site-a-site/wireguard/WireGuard-OPNsense-PNETLab.docx` (si génération réussie)
- `vpn-site-a-site/wireguard/WireGuard-OPNsense-PNETLab.pdf` (si génération réussie)

## 9. Prochaine action demandée

Dites-moi simplement : **« Console N1 ouverte »** (ou N2/N3), et précisez ce que vous voyez (écran login, shell, GUI). Je vous donnerai alors **la prochaine commande/action unique** à effectuer, puis vous me renverrez la sortie.