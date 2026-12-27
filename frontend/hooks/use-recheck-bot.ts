import { useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { api } from "@/lib/api-client";
import { keys } from "@/queries/discord";
import type { Channel, Guild } from "@/types/api";

// 쿼리를 다시 불러오면 결과가 나올 때까지 초대 화면이 사라지므로, 성공했을 때만 캐시에 넣는다.
export const useRecheckBot = (guildId: string) => {
  const queryClient = useQueryClient();

  return useMutation({
    meta: { inlineError: true },
    mutationFn: () =>
      Promise.all([
        api.get<Guild>(`/discord/${guildId}`),
        api.get<Channel[]>(`/discord/${guildId}/channels`),
      ]),
    onSuccess: ([guild, channels]) => {
      queryClient.setQueryData<Guild>(keys.guild(guildId), guild);
      queryClient.setQueryData<Channel[]>(keys.channels(guildId), channels);
      toast.success("봇이 서버에 들어왔습니다. 이제 알림을 등록해 보세요.");
    },
  });
};
