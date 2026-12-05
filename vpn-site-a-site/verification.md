# Vérification et dépannage - VPN site à site IPsec (profil vIOS/VPCS)

> **Important** : ces tests doivent être exécutés dans PNETLab. Ne concluez pas que le VPN fonctionne avant d’avoir observé les sorties réelles. Les commandes ci-dessous sont adaptées au profil **Cisco vIOS Router** et **VPCS** ; adaptez-les si votre image diffère.

## 1. Pré-check avant configuration

| Nœud | Commande | But |
|---|---|---|
| R1, R2, ISP | `show version` | Confirmer image/famille IOS et support crypto |
| R1, R2, ISP | `show ip interface brief` | Confirmer les noms d’interfaces réels |
| R1, R2 | `show crypto isakmp policy ?` / `show crypto ipsec transform-set ?` | Confirmer support IKEv1/IPsec |

Si les interfaces ne sont pas `GigabitEthernet0/0` et `GigabitEthernet0/1`, remplacez-les dans les fichiers `configs/*.cfg` avant collage.

## 2. Vérification progressive

| Étape | Où | Commande / action | Résultat attendu | Si échec |
|---|---|---|---|---|
| 1. Interfaces up | R1, R2, ISP | `show ip interface brief` | Interfaces LAN/WAN `up/up` avec bonnes IP | Câblage, `no shutdown`, mauvais nom d’interface |
| 2. IP postes | PC-A, PC-B | `show ip` | IP/masque/gateway conformes | Refaire `ip .../24 ...` et `save` |
| 3. Gateway locale | PC-A, PC-B | `ping 192.168.10.1` / `ping 192.168.20.1` | Réponse | LAN/switch/câblage/IP |
| 4. Routes | R1, R2 | `show ip route` | Default route via ISP, réseaux connectés | Ajouter `ip route 0.0.0.0 0.0.0.0 ...` |
| 5. WAN R1->R2 | R1 | `ping 10.0.23.2 source 10.0.12.1` | Succès | Adressage /30, ISP, câblage |
| 6. WAN R2->R1 | R2 | `ping 10.0.12.1 source 10.0.23.2` | Succès | Même diagnostic inverse |
| 7. Déclencher tunnel | PC-A | `ping 192.168.20.10 -c 5` | 1er paquet peut se perdre, puis réponses | Normal au départ ; sinon dépannage |
| 8. IKE Phase 1 | R1, R2 | `show crypto isakmp sa` | `QM_IDLE`/`ACTIVE` | PSK, policy, peer, routage WAN, UDP 500 |
| 9. IPsec Phase 2 | R1, R2 | `show crypto ipsec sa` | SA installées, `encaps/decaps > 0` | ACL intéressante, transform-set, crypto map |
| 10. Compteurs | R1, R2 | reping puis `show crypto ipsec sa` | Compteurs augmentent | Trafic ne passe pas dans le tunnel |
| 11. Retour | PC-B | `ping 192.168.10.10 -c 5` | Succès | ACL miroir, gateway, NAT exemption |

## 3. Commandes utiles

```cisco
! Base
show ip interface brief
show ip route
show running-config | section crypto
show running-config | section interface

! IKE / IPsec
show crypto isakmp sa
show crypto isakmp policy
show crypto ipsec sa
show crypto ipsec transform-set
show crypto map
show crypto session

! Debug (avec prudence)
debug crypto isakmp
debug crypto ipsec
! après test :
undebug all
```

```vpcs
show ip
ping 192.168.10.1
ping 192.168.20.10 -c 5
save
```

## 4. Résultats attendus

- Avant trafic intéressant : SA IKE/IPsec peuvent être absentes.
- Après ping inter-LAN : IKE établi, IPsec SA active, compteurs encaps/decaps > 0.
- Ping PC-A <-> PC-B réussi. 
- ISP n’a pas de routes vers 192.168.10.0/24 ni 192.168.20.0/24 ; le succès inter-LAN dépend donc du tunnel.

## 5. Dépannage

| Problème | Causes possibles | Vérifications | Correction |
|---|---|---|---|
| Pas de connectivité WAN | IP/masque, interface down, câble, route | `show ip interface brief`, `show ip route`, ping WAN | Corriger IP, `no shutdown`, câblage, route par défaut |
| Phase 1 KO | PSK différente, policy incompatible, peer incorrect | `show crypto isakmp sa`, `debug crypto isakmp` | Aligner encryption/hash/DH/auth/lifetime/PSK/peer |
| Phase 2 KO | Transform-set ou ACL proxy différente | `show crypto ipsec sa`, `debug crypto ipsec` | Aligner transform-set, mode tunnel, ACL miroir |
| Tunnel up mais ping KO | NAT intersite, gateway PC, firewall | `show access-lists`, `show run | section nat`, compteurs SA | Exempter NAT LAN-LAN, vérifier gateway PC |
| Un seul sens OK | ACL miroir/route retour | Compteurs encaps/decaps des deux côtés | Corriger ACL miroir, tester les deux sens |
| Pas de déclenchement | Pas de trafic intéressant | Ping depuis PC LAN, vérifier `match address` | Générer trafic depuis 192.168.10.0/24 vers 192.168.20.0/24 |
| Crypto non supporté | Image vIOS sans feature crypto ou syntaxe différente | `show version`, `?` sur crypto | Confirmer image ; alternative C7200 securityk9, ou adaptation VyOS/MikroTik |

## 6. Checklist à me renvoyer

- `show version | include IOS|vios|Version` (R1)
- `show ip interface brief` (R1, R2, ISP)
- `show ip route` (R1, R2, ISP)
- `ping 10.0.23.2 source 10.0.12.1` (R1)
- `show crypto isakmp sa` (R1, R2)
- `show crypto ipsec sa` (R1, R2)
- `ping 192.168.20.10 -c 5` (PC-A)
- `ping 192.168.10.10 -c 5` (PC-B)

Avec ces sorties, je pourrai confirmer si le VPN fonctionne ou corriger précisément la config pour votre image réelle.