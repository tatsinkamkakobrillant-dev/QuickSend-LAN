# Laboratoire VPN site à site IPsec - PNETLab

## 1. Résumé exécutif

Ce dossier propose une **conception complète, documentée et prête à adapter** pour un laboratoire PNETLab reliant deux réseaux locaux distants par un **VPN site à site IPsec (IKEv1)** à travers un réseau WAN simulé.

> **État important** : je n’ai pas accès direct à votre nœud PNETLab. Je n’ai pas pu vérifier les versions exactes des images installées ; la sélection ci-dessous est faite sur la base des **noms d’images disponibles** que vous avez communiqués. Les configurations sont adaptées au profil **Cisco vIOS Router** (syntaxe IOS-like), mais doivent être validées sur votre image réelle. **Aucun test réel n’a été exécuté** ; ne considérez pas le VPN comme fonctionnel tant que les vérifications n’ont pas été faites dans PNETLab.

## 2. Équipements PNETLab recommandés (à ajouter)

Sélection recommandée, compatible avec un VPN IPsec classique et simple à dépanner :

| Équipement | Image PNETLab à sélectionner | Quantité | Nom proposé | Rôle |
|---|---:|---:|---|---|
| Routeur VPN Site A | **Cisco vIOS Router** | 1 | `R1-SITE-A` | Passerelle LAN A, terminaison VPN |
| Routeur WAN/FAI | **Cisco vIOS Router** | 1 | `ISP` | Routage WAN simulé entre R1 et R2 uniquement |
| Routeur VPN Site B | **Cisco vIOS Router** | 1 | `R2-SITE-B` | Passerelle LAN B, terminaison VPN |
| Switch LAN | **Cisco vIOS Switch** | 2 | `SW-A`, `SW-B` | Connexion LAN côté site (optionnel mais recommandé) |
| Poste de test | **Virtual PC (VPCS)** | 2 | `PC-A`, `PC-B` | Tests ping/connectivité intersite |

**Total : 7 nœuds** (5 si vous omettez les switches et connectez les VPCS directement aux routeurs).

### Pourquoi ce choix

- **Cisco vIOS Router** : profil IOS adapté aux labs de routage/VPN ; syntaxe `crypto isakmp`/`crypto map` généralement utilisée dans les devoirs IPsec. *La version exacte et le support crypto doivent être confirmés sur votre image.*
- **VPCS** : léger, idéal pour tester IP/ping/gateway.
- **vIOS Switch** : pratique pour représenter un LAN ; peut être remplacé par un switch Ethernet natif PNETLab si disponible.

### Alternatives possibles (si besoin)

| Alternative | Quand l’utiliser | Limite / point à vérifier |
|---|---|---|
| Cisco C7200 / C3725 (Dynamips) | Si vIOS Router absent ou image IOS avec securityk9 | Support IPsec dépend de l’image IOS exacte ; interfaces souvent `FastEthernet0/0` ; config à adapter |
| MikroTik RouterOS / VyOS | Si vous voulez une stack non-Cisco | Syntaxe totalement différente ; adaptation possible sur demande |
| OPNsense/pfSense/Fortinet | Si le devoir accepte des pare-feux | Config GUI/CLI spécifique ; plus lourde pour un simple labo IKEv1 |

> **Recommandation ferme pour ce devoir** : utilisez **3 x Cisco vIOS Router + 2 x VPCS (+ 2 x vIOS Switch optionnels)**, sauf contrainte imposée par votre enseignant.

## 3. Fichiers livrés

| Fichier | Rôle |
|---|---|
| `README.md` | Objectifs, équipements, hypothèses, analyse, procédure PNETLab, présentation pédagogique, résumé oral. |
| `topology.md` | Topologie, connexions, plan d’adressage et justification. |
| `configs/R1-SITE-A.cfg` | Configuration adaptée au profil vIOS Router - Site A. |
| `configs/R2-SITE-B.cfg` | Configuration adaptée au profil vIOS Router - Site B. |
| `configs/ISP.cfg` | Configuration adaptée au profil vIOS Router - ISP. |
| `configs/PC-A.txt` | Paramètres IP VPCS Site A. |
| `configs/PC-B.txt` | Paramètres IP VPCS Site B. |
| `verification.md` | Vérifications, résultats attendus, dépannage et checklist de tests. |
| `docs/rapport-vpn-pnetlab.html` | Rapport explicatif (source du PDF). |
| `docs/rapport-vpn-pnetlab.pdf` | Rapport PDF généré. |

## 4. Informations observées / à confirmer

### Faits vérifiés
- Dossier de travail : projet `QuickSend-LAN`. Le livrable VPN est isolé dans `vpn-site-a-site/`.
- Aucun fichier `.unl`, inventaire PNETLab ou consigne VPN imposée trouvé dans le projet avant cette adaptation.
- Vous avez indiqué les images visibles dans PNETLab ; je n’ai pas de visibilité directe sur leurs versions exactes, interfaces ou templates.

### À confirmer dans PNETLab
1. **Version/template exact** de Cisco vIOS Router et support `crypto isakmp` / `crypto ipsec`.
2. **Noms d’interfaces** réels (`show ip interface brief`). Les configs utilisent `GigabitEthernet0/0` et `GigabitEthernet0/1` comme hypothèse.
3. **Type de switch** : vIOS Switch ou Ethernet switch natif PNETLab.
4. **Capacités VPCS** : syntaxe `ip`, `save`, `ping`.
5. Toute contrainte imposée par le devoir (adressage, noms, IKEv1/IKEv2, algorithmes).

## 5. Hypothèses retenues

| Élément | Hypothèse | Type |
|---|---|---|
| Images | 3x Cisco vIOS Router, 2x vIOS Switch, 2x VPCS | Hypothèse basée sur votre liste |
| Type de VPN | Site à site IPsec, IKEv1 | Hypothèse |
| LAN A | `192.168.10.0/24` | Hypothèse |
| LAN B | `192.168.20.0/24` | Hypothèse |
| WAN R1-ISP | `10.0.12.0/30` | Hypothèse |
| WAN ISP-R2 | `10.0.23.0/30` | Hypothèse |
| Authentification | PSK fictive de laboratoire `LabVPN2026!` | Hypothèse labo |
| Routage | Routes statiques par défaut sur R1/R2 ; ISP sans routes LAN | Hypothèse |
| NAT | Exemption NAT intersite incluse en exemple | Hypothèse |

## 6. Analyse des besoins

### Besoin fonctionnel
Relier deux réseaux locaux distants via un WAN simulé, avec chiffrement du trafic inter-LAN.

### Pourquoi un VPN site à site
- Connecte deux réseaux entiers en permanence.
- IPsec protège confidentialité, intégrité, authenticité.
- IKEv1 négocie les SA et clés.
- L’ISP simule Internet sans connaître les routes privées internes.

## 7. Où mettre les configurations dans PNETLab

Je n’ai pas accès à PNETLab, donc les configurations sont **dans ce dossier projet**, pas dans PNETLab. Pour les appliquer :

1. Dans PNETLab, créez les nœuds du tableau §2.
2. Câblez selon `topology.md`.
3. Démarrez chaque nœud et ouvrez sa console.
4. Pour chaque **vIOS Router** :
   - `enable`
   - `configure terminal`
   - collez le contenu du fichier `configs/<NOM>.cfg` **après adaptation des interfaces**
   - `end`
   - `write memory`
5. Pour chaque **VPCS** :
   - `ip 192.168.10.10/24 192.168.10.1` (PC-A) ou `ip 192.168.20.10/24 192.168.20.1` (PC-B)
   - `save`
6. Si votre PNETLab propose “Startup config/Export/Import config” pour le nœud, vous pouvez l’utiliser, mais le libellé dépend de la version. Le copier-coller console est la méthode fiable.

## 8. Procédure PNETLab pas à pas

1. **Vérifier les images** : Node/Templates → confirmer que Cisco vIOS Router, vIOS Switch, VPCS sont disponibles.
2. **Créer le lab** : nom `VPN-Site-to-Site-IPsec`.
3. **Ajouter les nœuds** : 3 vIOS Router, 2 vIOS Switch, 2 VPCS.
4. **Renommer** : `R1-SITE-A`, `ISP`, `R2-SITE-B`, `SW-A`, `SW-B`, `PC-A`, `PC-B`.
5. **Câbler** : voir `topology.md`.
6. **Démarrer** tous les nœuds.
7. **Configurer** avec les fichiers `configs/`.
8. **Sauvegarder** le lab et les configs (`write memory` / `save`).

## 9. Présentation pédagogique

- **VPN** : tunnel logique sécurisé sur réseau non fiable.
- **Site à site vs accès distant** : réseau↔réseau permanent vs utilisateur↔réseau.
- **IKEv1** : Phase 1 (ISAKMP SA, auth PSK, DH) + Phase 2 (IPsec SA, trafic intéressant).
- **IPsec ESP** : chiffrement + intégrité + authentification des données.
- **Trafic protégé** : uniquement `192.168.10.0/24 <-> 192.168.20.0/24`.
- **Limites PNETLab** : simulation, versions/images variables, PSK labo, pas de performances réelles.

## 10. Résumé pour présentation orale

> « J’ai conçu un VPN site à site IPsec dans PNETLab avec trois routeurs Cisco vIOS Router, deux switches vIOS, et deux VPCS. R1 et R2 terminent le tunnel IPsec/IKEv1 entre les LAN 192.168.10.0/24 et 192.168.20.0/24, tandis qu’ISP simule Internet et ne connaît que les réseaux WAN /30. IKEv1 négocie les paramètres de sécurité avec une clé prépartagée, puis IPsec chiffre uniquement le trafic intéressant entre les deux LAN. J’ai fourni les configurations adaptées au profil vIOS, une procédure de test et un guide de dépannage. Les tests réels restent à exécuter dans PNETLab car je n’ai pas accès aux consoles ni aux versions exactes des images. »

## 11. État

- **Configurations** : préparées et adaptées au profil vIOS Router sélectionné.
- **Tests** : **non exécutés**. Ne pas conclure au fonctionnement avant validation réelle.
- **Fichier .unl** : non généré (dépend du format/version PNETLab et des templates).
