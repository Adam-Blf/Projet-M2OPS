# Bot Discord de La gazette

Un bot que l'equipe met dans son serveur Discord. Il lit l'edition deja publiee
par le pipeline (le JSON du TD 7) et la restitue sur demande.

Il ne porte pas les alertes. Celles du TD 8 partent sur Discord par Grafana
(`terraform/grafana/contact-discord.yaml`) seulement si `ALERT_WEBHOOK_URL` est
renseigne ; sinon elles se lisent dans Grafana (Alerting, Alert rules). Le bot, lui,
repond a des commandes.

## Commandes

| Commande | Effet |
|---|---|
| `/gazette` | poste l'edition du jour : un encart par theme, titres cliquables vers l'article |
| `/etat` | dit la fraicheur de l'edition (a jour ou en retard), en message ephemere |

## Mettre le bot dans un serveur

1. Portail developpeur : https://discord.com/developers/applications, `New Application`,
   nommez-la `La gazette`.
2. Onglet `Bot` : `Add Bot`. Aucun intent privilegie n'est requis (le bot n'utilise que
   les commandes slash). Decochez `Require OAuth2 Code Grant`.
3. Onglet `Bot`, `Reset Token` : copiez le jeton **directement dans votre `.env` local**
   (`DISCORD_BOT_TOKEN=...`). Ne le commitez jamais : un jeton pousse sur un depot est
   scanne et detourne en minutes, et la CI `gitleaks` le bloquerait.
4. Invitez le bot avec cette URL (remplacez `CLIENT_ID` par l'identifiant d'application
   visible dans l'onglet `General Information`) :

   ```
   https://discord.com/oauth2/authorize?client_id=CLIENT_ID&permissions=18432&scope=bot+applications.commands
   ```

   `permissions=18432` = Envoyer des messages + Integrer des liens, le minimum pour poster
   l'edition. Choisissez le serveur, autorisez.

## Lancer le bot

```bash
pip install -r bot/requirements.txt
# renseignez .env : DISCORD_BOT_TOKEN, EDITION_JSON (URL ou chemin du JSON d'edition),
# et, pour des commandes immediates, DISCORD_GUILD_ID
python -m bot.gazette_bot
```

`EDITION_JSON` pointe vers la sortie de `src/edition.py` : une URL (l'edition servie par
nginx) ou un fichier local. Le bot ne touche pas la base ; il lit l'edition deja publiee,
donc il peut tourner n'importe ou, sans acces a la production.

## Securite

Rien de secret n'est dans le depot. Le jeton vit dans `.env` (ignore par git), jamais
ailleurs. Le bot n'a aucun intent privilegie, ne lit pas les messages du serveur, et ne
demande que le droit de poster. S'il fuite, `Reset Token` dans le portail l'invalide.
