import { useCallback, useMemo } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { toast } from "sonner";
import { authMutations } from "@/queries/auth";
import { ACCESS_TOKEN } from "@/constants/cookies";
import routeMap from "@/constants/route-map";
import { removeCookie, setCookie } from "@/lib/cookie";
import { sendGAEvent } from "@next/third-parties/google";

const OAUTH_STATE_KEY = "discord-oauth-state";
const LOGIN_RETURN_KEY = "login-return-path";

/** 로그인이 끝나면 대시보드 대신 돌아올 사이트 안의 경로를 저장합니다. */
export const saveLoginReturnPath = (path: string) => {
  sessionStorage.setItem(LOGIN_RETURN_KEY, path);
};

const takeLoginReturnPath = () => {
  const path = sessionStorage.getItem(LOGIN_RETURN_KEY);
  sessionStorage.removeItem(LOGIN_RETURN_KEY);
  return path;
};

export const useAuth = () => {
  const router = useRouter();
  const queryClient = useQueryClient();

  const loginWithDiscord = useCallback(() => {
    sendGAEvent("event", "login_attempt");
    const state = crypto.randomUUID();
    sessionStorage.setItem(OAUTH_STATE_KEY, state);
    const url = new URL(process.env.NEXT_PUBLIC_DISCORD_OAUTH_URL as string);
    url.searchParams.set("state", state);
    window.location.href = url.toString();
  }, []);

  const loginMutation = useMutation({
    mutationFn: authMutations.login,
    onSuccess: (res) => {
      const expires = new Date(Date.now() + res.expires_in * 1000);

      setCookie(ACCESS_TOKEN.key, res.access_token, {
        expires: expires,
      });

      sendGAEvent("event", "login");

      toast.success("로그인했습니다.");
      router.replace(takeLoginReturnPath() ?? routeMap.DASHBOARD.HOME);
    },
    onError: (error) => {
      console.error("Login Failed", error);
      sendGAEvent("event", "exception", { description: "login_failed" });
      router.replace(routeMap.AUTH.LOGIN);
    },
  });

  const logout = useCallback(() => {
    removeCookie(ACCESS_TOKEN.key);
    queryClient.clear();
    sendGAEvent("event", "logout");
    toast.success("로그아웃했습니다.");
    router.replace(routeMap.HOME);
  }, [queryClient, router]);

  const { mutate: exchangeCode } = loginMutation;

  const verifySession = useCallback(
    (code: string, state: string | null) => {
      const savedState = sessionStorage.getItem(OAUTH_STATE_KEY);
      sessionStorage.removeItem(OAUTH_STATE_KEY);

      if (!state || state !== savedState) {
        sendGAEvent("event", "exception", {
          description: "oauth_state_mismatch",
        });
        toast.error("로그인 요청을 확인할 수 없습니다. 다시 로그인해 주세요.");
        router.replace(routeMap.AUTH.LOGIN);
        return;
      }

      exchangeCode(code);
    },
    [exchangeCode, router],
  );

  return useMemo(
    () => ({
      redirectToDiscord: loginWithDiscord,
      verifySession,
      logout,
    }),
    [loginWithDiscord, verifySession, logout],
  );
};
