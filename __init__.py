"""Module natif Hermès Desktop. L'examen du dépôt ne crée aucun profil."""
from hermes_sdk import CommandContext, Plugin, SetupContext

plugin = Plugin()


@plugin.setup
def setup(ctx: SetupContext):
    """Installer le profil uniquement lorsque le propriétaire active le plugin."""
    from .desktop import prepare
    prepare(ctx.services.profile_home, ctx.services.state, ctx.services.settings)


@plugin.command("transparence", "Afficher l’état du profil bénévole Transparence Europe")
def status(ctx: CommandContext, args: str) -> str:
    from .desktop import status_text
    return status_text(ctx.services.profile_home)
