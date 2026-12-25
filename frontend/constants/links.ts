export const SITE_URL = "https://chzzk.junah.dev";
export const BOT_INVITE_URL =
  "https://discord.com/oauth2/authorize?client_id=1191657232480350238&permissions=137439398912&scope=bot";
export const getBotInviteUrl = (guildId: string | null) =>
  guildId && /^\d{17,20}$/.test(guildId)
    ? `${BOT_INVITE_URL}&guild_id=${guildId}`
    : BOT_INVITE_URL;
export const SUPPORT_SERVER_INVITE_URL =
  "https://discord.com/invite/jUuCxtyySK";
export const GITHUB_USER_URL = "https://github.com/junah201";
export const GITHUB_REPO_URL = `${GITHUB_USER_URL}/chzzk-discord-bot`;
