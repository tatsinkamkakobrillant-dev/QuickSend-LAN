# Topologie et plan d’adressage

## 1. Équipements à ajouter dans PNETLab

| Qté | Image PNETLab | Nom | Rôle |
|---:|---|---|---|
| 1 | Cisco vIOS Router | R1-SITE-A | Routeur VPN Site A |
| 1 | Cisco vIOS Router | ISP | Routeur WAN intermédiaire |
| 1 | Cisco vIOS Router | R2-SITE-B | Routeur VPN Site B |
| 1 | Cisco vIOS Switch | SW-A | Switch LAN Site A (optionnel) |
| 1 | Cisco vIOS Switch | SW-B | Switch LAN Site B (optionnel) |
| 1 | Virtual PC (VPCS) | PC-A | Poste test Site A |
| 1 | Virtual PC (VPCS) | PC-B | Poste test Site B |

> Versions exactes non visibles : vérifiez les templates/images installés dans votre PNETLab avant déploiement.

## 2. Topologie logique

```mermaid
flowchart LR
    subgraph SITE_A[Site A - 192.168.10.0/24]
        PC_A[PC-A VPCS
192.168.10.10/24
GW 192.168.10.1]
        SW_A[(SW-A
vIOS Switch)]
        PC_A --- SW_A
    end

    subgraph WAN[WAN simulé - ISP]
        ISP[ISP
vIOS Router
Pas de route vers LAN]
    end

    subgraph SITE_B[Site B - 192.168.20.0/24]
        SW_B[(SW-B
vIOS Switch)]
        PC_B[PC-B VPCS
192.168.20.10/24
GW 192.168.20.1]
        SW_B --- PC_B
    end

    R1[R1-SITE-A
vIOS Router
Gi0/0: 192.168.10.1/24
Gi0/1: 10.0.12.1/30]
    R2[R2-SITE-B
vIOS Router
Gi0/0: 192.168.20.1/24
Gi0/1: 10.0.23.2/30]

    SW_A ---|Gi0/0| R1
    R1 ---|Gi0/1 10.0.12.0/30| ISP
    ISP ---|Gi0/1 10.0.23.0/30| R2
    R2 ---|Gi0/0| SW_B
```

## 3. Connexions à câbler

| Lien | Équipement A | Interface A | Équipement B | Interface B | Sous-réseau |
|---|---|---|---|---|---|
| L1 | PC-A | eth0 | SW-A | Gi0/0 (ou port dispo) | 192.168.10.0/24 |
| L2 | SW-A | Gi0/1 (ou port dispo) | R1-SITE-A | Gi0/0 | 192.168.10.0/24 |
| L3 | R1-SITE-A | Gi0/1 | ISP | Gi0/0 | 10.0.12.0/30 |
| L4 | ISP | Gi0/1 | R2-SITE-B | Gi0/1 | 10.0.23.0/30 |
| L5 | R2-SITE-B | Gi0/0 | SW-B | Gi0/1 (ou port dispo) | 192.168.20.0/24 |
| L6 | SW-B | Gi0/0 (ou port dispo) | PC-B | eth0 | 192.168.20.0/24 |

> **Vérification obligatoire** : sur vIOS, les interfaces peuvent être `GigabitEthernet0/0..`, `Gi0/0..` ou autres selon le template. Utilisez `show ip interface brief` avant d’appliquer les configs.

## 4. Plan d’adressage

| Équipement | Interface | Adresse IPv4 | Masque | Passerelle | Rôle |
|---|---|---|---|---|---|
| PC-A | eth0 | 192.168.10.10 | 255.255.255.0 (/24) | 192.168.10.1 | Poste test Site A |
| R1-SITE-A | Gi0/0 | 192.168.10.1 | 255.255.255.0 (/24) | — | Passerelle LAN A |
| R1-SITE-A | Gi0/1 | 10.0.12.1 | 255.255.255.252 (/30) | 10.0.12.2 (default route) | WAN / terminaison VPN |
| ISP | Gi0/0 | 10.0.12.2 | 255.255.255.252 (/30) | — | Vers R1 |
| ISP | Gi0/1 | 10.0.23.1 | 255.255.255.252 (/30) | — | Vers R2 |
| R2-SITE-B | Gi0/1 | 10.0.23.2 | 255.255.255.252 (/30) | 10.0.23.1 (default route) | WAN / terminaison VPN |
| R2-SITE-B | Gi0/0 | 192.168.20.1 | 255.255.255.0 (/24) | — | Passerelle LAN B |
| PC-B | eth0 | 192.168.20.10 | 255.255.255.0 (/24) | 192.168.20.1 | Poste test Site B |

## 5. Sélecteurs IPsec (trafic intéressant)

| Sens | Source | Destination | Action |
|---|---|---|---|
| A → B | 192.168.10.0/24 | 192.168.20.0/24 | Chiffrer (ESP) |
| B → A | 192.168.20.0/24 | 192.168.10.0/24 | Chiffrer (ESP) |
| Autre | * | * | Hors tunnel |

## 6. Contrôles de cohérence

- Pas de chevauchement : 192.168.10.0/24, 192.168.20.0/24, 10.0.12.0/30, 10.0.23.0/30.
- Passerelles PC correctes.
- Routes par défaut R1→ISP, R2→ISP. ISP sans route vers LAN.
- ACL crypto miroir exactes.
- NAT exemption avant NAT overload si NAT activé.
