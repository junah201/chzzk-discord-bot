import { sendGAEvent } from "@next/third-parties/google";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api-client";
import type { ProductType } from "@/constants/payment";
import { keys } from "@/queries/discord";
import type { Guild, Order, PaymentRequest } from "@/types/api";

const PENDING_REFETCH_INTERVAL = 60 * 1000;

// 서버 정보 쿼리는 실패하면 페이지 전체가 오류 화면으로 바뀌므로, 다시 불러와야 하는 결제 상태는 따로 조회한다.
export const useGuildStatus = (guildId: string | null) => {
  const queryClient = useQueryClient();

  return useQuery({
    queryKey: keys.guildStatus(guildId),
    queryFn: async () => {
      const status = await api.get<Guild>(`/discord/${guildId}`);
      const withSlots = (guild: Guild): Guild => ({
        ...guild,
        current_count: status.current_count,
        max_limit: status.max_limit,
      });
      queryClient.setQueryData<Guild>(keys.guild(guildId), (old) =>
        old ? withSlots(old) : old,
      );
      queryClient.setQueryData<Guild[]>(keys.guilds(), (old) =>
        old?.map((guild) => (guild.id === guildId ? withSlots(guild) : guild)),
      );
      return status;
    },
    initialData: () => {
      const guild = queryClient.getQueryData<Guild>(keys.guild(guildId));
      // 서버 목록에서 가져온 값에는 결제 상태가 없다.
      return guild && "payment_request" in guild ? guild : undefined;
    },
    initialDataUpdatedAt: () =>
      queryClient.getQueryState(keys.guild(guildId))?.dataUpdatedAt,
    enabled: !!guildId,
    staleTime: 1000 * 10,
    // 새 탭에서 봇을 초대하고 돌아온 경우에도 다시 확인한다.
    refetchOnWindowFocus: ({ state }) =>
      state.status === "error" ||
      state.data?.payment_request?.status === "PENDING",
    refetchInterval: ({ state }) =>
      state.data?.payment_request?.status === "PENDING"
        ? PENDING_REFETCH_INTERVAL
        : false,
    meta: { inlineError: true },
  });
};

export const useCreatePaymentRequest = (guildId: string | null) => {
  const queryClient = useQueryClient();

  return useMutation({
    meta: { inlineError: true },
    mutationFn: (data: { product_type: ProductType; depositor_name: string }) =>
      api.post<PaymentRequest>(`/discord/${guildId}/payment-requests`, data, {
        timeout: 30000,
      }),
    onSuccess: (paymentRequest, variables) => {
      sendGAEvent("event", "payment_request", {
        product_type: variables.product_type,
      });
      queryClient.setQueryData<Guild>(keys.guildStatus(guildId), (old) =>
        old ? { ...old, payment_request: paymentRequest } : old,
      );
    },
    onError: () => {
      // 응답만 받지 못하고 신청은 저장됐을 수 있으므로 상태를 다시 확인한다.
      queryClient.invalidateQueries({ queryKey: keys.guildStatus(guildId) });
    },
  });
};

export const useGuildOrders = (guildId: string, enabled: boolean) =>
  useQuery({
    queryKey: keys.orders(guildId),
    queryFn: () => api.get<Order[]>(`/discord/${guildId}/orders`),
    enabled,
    meta: { inlineError: true },
  });
