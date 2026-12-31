export const getChzzkChannelUrl = (chzzkId: string) => {
  return `https://chzzk.naver.com/${chzzkId}`;
};

export const getChzzkLiveUrl = (chzzkId: string) => {
  return `https://chzzk.naver.com/live/${chzzkId}`;
};

const CHZZK_ID_PATTERN = /^[0-9a-f]{32}$/i;
const CHZZK_CHANNEL_URL_PATTERN =
  /^(?:https?:\/\/)?(?:m\.)?chzzk\.naver\.com\/(?:live\/)?([0-9a-f]{32})(?:[/?#].*)?$/i;

/** 치지직 채널 주소, 라이브 주소, ID에서 32자리 채널 ID를 추출한다. 찾지 못하면 undefined */
export const parseChzzkId = (input: string) => {
  const value = input.trim();
  const id = CHZZK_ID_PATTERN.test(value)
    ? value
    : value.match(CHZZK_CHANNEL_URL_PATTERN)?.[1];
  return id?.toLowerCase();
};

export const getChzzkChannelImageUrl = (chzzkImageUrl: string | undefined) => {
  if (!chzzkImageUrl)
    return "https://ssl.pstatic.net/cmstatic/nng/img/img_anonymous_square_gray_opacity2x.png?type=f120_120_na";
  return chzzkImageUrl;
};

export const getDiscordChannelUrl = (guildId: string, channelId: string) => {
  return `https://discord.com/channels/${guildId}/${channelId}`;
};

export const getDiscordIconUrl = (
  serverId: string,
  iconHash: string | null | undefined,
  size: 64 | 128 | 256 | 512 = 64,
) => {
  if (!iconHash) return undefined;
  return `https://cdn.discordapp.com/icons/${serverId}/${iconHash}.webp?size=${size}`;
};

export const getDiscordUserAvatarUrl = (
  userId: string | undefined,
  avatarHash: string | null | undefined,
  size: 64 | 128 | 256 | 512 = 64,
) => {
  if (!userId) return undefined;
  if (!avatarHash)
    return `https://cdn.discordapp.com/embed/avatars/${
      parseInt(userId, 10) % 5
    }.png?size=${size}`;
  return `https://cdn.discordapp.com/avatars/${userId}/${avatarHash}.webp?size=${size}`;
};
