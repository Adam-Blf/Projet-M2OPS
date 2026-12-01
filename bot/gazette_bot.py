"""Bot Discord de La gazette.

Un bot que l'equipe met dans son serveur Discord. Il lit l'edition deja publiee
par le pipeline (le JSON du TD 7) et la restitue sur demande, et dit l'etat du
jour. Il ne porte pas les alertes : Grafana les envoie sur Discord seulement si
ALERT_WEBHOOK_URL est renseigne (`terraform/grafana/contact-discord.yaml`). Le bot,
lui, repond a des commandes et peut poster l'edition chaque matin.

Configuration par l'environnement (rien de secret dans le depot) :

- `DISCORD_BOT_TOKEN`  le jeton du bot (cree dans le portail developpeur, garde
                       hors de git : il vit dans `.env`, ignore).
- `EDITION_JSON`       l'edition du jour : une URL http(s) ou un chemin de fichier
                       local vers le JSON produit par `src/edition.py`.
- `DISCORD_GUILD_ID`   facultatif : l'identifiant du serveur, pour que les
                       commandes slash apparaissent tout de suite a l'ajout.
- `GAZETTE_CHANNEL_ID` facultatif : le salon ou poster l'edition du matin.

Lancer : `pip install -r bot/requirements.txt` puis `python -m bot.gazette_bot`.
"""

from __future__ import annotations

import json
import logging
import os
from datetime import UTC, date, datetime
from pathlib import Path

import discord
import httpx
from discord import app_commands

log = logging.getLogger("gazette-bot")
MAX_THEMES = 8
MAX_TITRES = 5
ENCRE = 0x001329  # couleur de marque, pour les encarts


def _load_edition() -> dict | None:
    """Charge l'edition du jour depuis une URL ou un fichier local, ou None."""
    source = os.environ.get("EDITION_JSON", "").strip()
    if not source:
        return None
    try:
        if source.startswith(("http://", "https://")):
            resp = httpx.get(source, timeout=10.0, follow_redirects=True)
            resp.raise_for_status()
            return resp.json()
        return json.loads(Path(source).read_text(encoding="utf-8"))
    except (httpx.HTTPError, OSError, ValueError) as exc:
        log.warning("edition illisible (%s) : %s", source, exc)
        return None


def _edition_embeds(edition: dict) -> list[discord.Embed]:
    """Transforme l'edition en encarts Discord, un par theme."""
    jour = edition.get("jour", "?")
    themes = edition.get("themes", [])
    tete = discord.Embed(
        title=f"La gazette, edition du {jour}",
        description=f"{len(themes)} themes aujourd'hui. Les titres renvoient a l'article.",
        color=ENCRE,
    )
    embeds = [tete]
    for theme in themes[:MAX_THEMES]:
        nom = theme.get("nom", "Theme")
        lignes = []
        for titre in theme.get("titres", [])[:MAX_TITRES]:
            texte = titre.get("titre", "sans titre")
            lien = titre.get("lien", "")
            source = titre.get("source", "")
            lignes.append(f"- [{texte}]({lien}) - {source}" if lien else f"- {texte} - {source}")
        corps = "\n".join(lignes) or "(pas de titre)"
        emb = discord.Embed(title=nom, description=corps, color=ENCRE)
        taille = theme.get("taille")
        if taille is not None:
            emb.set_footer(text=f"{taille} articles sur ce theme")
        embeds.append(emb)
    return embeds


def _etat(edition: dict | None) -> str:
    """Un message court sur l'etat du jour, lisible par l'equipe."""
    if edition is None:
        return "Aucune edition lisible. Verifiez `EDITION_JSON` et que le pipeline a publie."
    jour = edition.get("jour", "?")
    themes = edition.get("themes", [])
    frais = jour == date.today().isoformat()
    etat = "a jour" if frais else "en retard (ce n'est pas l'edition du jour)"
    return f"Edition du {jour}, {len(themes)} themes, {etat}."


class GazetteBot(discord.Client):
    """Le client : pas d'intents de contenu de message, tout passe par les commandes."""

    def __init__(self) -> None:
        super().__init__(intents=discord.Intents.none())
        self.tree = app_commands.CommandTree(self)

    async def setup_hook(self) -> None:
        guild_id = os.environ.get("DISCORD_GUILD_ID", "").strip()
        if guild_id.isdigit():
            guild = discord.Object(id=int(guild_id))
            self.tree.copy_global_to(guild=guild)
            await self.tree.sync(guild=guild)
        else:
            await self.tree.sync()

    async def on_ready(self) -> None:
        log.info("connecte comme %s a %d serveur(s)", self.user, len(self.guilds))


bot = GazetteBot()


@bot.tree.command(name="gazette", description="Afficher l'edition du jour de La gazette")
async def gazette(interaction: discord.Interaction) -> None:
    await interaction.response.defer(thinking=True)
    edition = _load_edition()
    if edition is None:
        await interaction.followup.send(_etat(None))
        return
    await interaction.followup.send(embeds=_edition_embeds(edition))


@bot.tree.command(name="etat", description="Etat du pipeline : fraicheur de l'edition")
async def etat(interaction: discord.Interaction) -> None:
    await interaction.response.send_message(_etat(_load_edition()), ephemeral=True)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    token = os.environ.get("DISCORD_BOT_TOKEN", "").strip()
    if not token:
        raise SystemExit("DISCORD_BOT_TOKEN manquant : definir dans .env (jamais commite).")
    log.info("demarrage du bot a %s", datetime.now(UTC).isoformat(timespec="seconds"))
    bot.run(token, log_handler=None)


if __name__ == "__main__":
    main()
