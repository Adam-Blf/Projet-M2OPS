# Securite : secrets et chiffrement

Deux questions du TD 9, verifiees et non supposees : ou vivent les secrets et comment les
faire tourner, et ce qui est chiffre en transit et au repos. L'infrastructure elle-meme
(Terraform, reconstruction, cout, optimisation) est dans `docs/infra.md`.

## Inventaire des secrets

Aucun secret n'est dans le depot ni dans une image. Ils sont injectes par l'environnement.

| Secret | Ou il vit | D'ou il vient | Comment le faire tourner |
|---|---|---|---|
| Mot de passe PostgreSQL | fichier `.env` (en `600`, ignore par git), puis Secret k8s `m2ops-db` | choisi a l'installation | changer dans `.env`, relancer le deploiement, puis `ALTER USER` sur la base |
| Webhook d'alerte (`ALERT_WEBHOOK_URL`) | `.env`, puis Secret k8s `m2ops-alert` | URL donnee par Discord ou Slack | regenerer l'URL cote Discord ou Slack, la remettre dans `.env`, redeployer |
| Mots de passe Grafana (admin, role de lecture) | Secret k8s `m2ops-grafana` | tires au hasard par Terraform (`random_password`), gardes dans l'etat | `terraform apply -replace` sur la ressource `random_password`, qui les retire |
| Etat Terraform (`terraform.tfstate`) | disque de la machine de prod, en `600` | genere par Terraform | contient les mots de passe en clair : jamais commite, sauvegarde a part |

**Chemin d'injection** : `.env` (jamais commite) vers variables Terraform `TF_VAR_*` par
`bin/tf`, vers Secrets Kubernetes, vers variables d'environnement des pods par `env_from`. Le
mot de passe n'apparait jamais dans la description d'un pod (il est reference, pas inscrit).

**`.env.example`** liste chaque variable attendue avec une valeur factice, pour qu'une
nouvelle personne sache quoi remplir sans qu'aucun secret reel ne soit au depot.

**Si un secret a fuite** : le revoquer et le regenerer d'abord (un secret commite est
considere comme compromis meme apres suppression), puis le purger de l'historique git
(`git filter-repo`), puis forcer sa rotation partout ou il est injecte.

## Chiffrement, verifie

### En transit

| Flux | Etat | Verifie |
|---|---|---|
| Collecte vers les sources | HTTPS | 212 URL sur 212 dans `sources.csv` commencent par `https` (aucune en `http:`) |
| Edition vers le lecteur | HTTPS, `https://servemilien.tail1431b2.ts.net:8443/` | `tailscale serve` termine le TLS (certificat Let's Encrypt du domaine ts.net) et relaie vers le NodePort 30080 ; reserve au reseau Tailscale, rien n'est expose sur Internet (01/12/2026) |
| Application vers la base | en clair, reseau interne k3s (`sslmode: disable`) | le trafic ne quitte pas la machine ; la base n'est pas joignable de l'exterieur |
| Grafana vers la base | en clair, meme reseau interne | role de lecture seule, meme reseau prive |

**A faire avant toute exposition publique** (porte par le TD 9, Emilien) : une terminaison
TLS devant l'edition (reverse proxy et certificat), et `sslmode: require` si la base devait
un jour etre jointe hors de la machine.

### Au repos

| Donnee | Etat | Note |
|---|---|---|
| Base PostgreSQL | sur le disque de la machine de prod | **non chiffre** : `lsblk` sur `servemilien` le 01/12 montre `sda2` en ext4 direct, sans LUKS ni `dm-crypt` (`/dev/mapper` ne contient que `control`) |
| Sauvegardes (`pg_dump`) | meme disque, dossier `backups` | memes conditions que la base ; dossier en `1000:1000`, non expose |
| Articles bruts | base, puis purges a 7 jours | pas de donnees personnelles (titres et liens publics seulement) |

Aucune donnee personnelle n'est stockee : la gazette ne traite que des titres, extraits
courts et liens publics. Le risque au repos porte donc sur des donnees deja publiques.

Ce que le disque en clair expose vraiment, ce sont les secrets : l'etat Terraform (mots de
passe en clair, fichier en 600 chez Emilien) et le `.env`. Un vol du disque les donnerait.
Chiffrer le disque d'un serveur deja installe demande une reinstallation ; nous ne le
faisons pas pour une machine personnelle prete au projet, et nous l'ecrivons ici. En cas de
bascule sur Azure, la base geree et le stockage sont chiffres au repos par defaut.
