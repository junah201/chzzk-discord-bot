"use client";

import { use, useEffect, useEffectEvent } from "react";
import { sendGAEvent } from "@next/third-parties/google";
import { focusManager } from "@tanstack/react-query";
import { Bot, ExternalLink, Loader2, Plus, RefreshCcw } from "lucide-react";
import { LinkButton } from "@/components/ui/link-button";
import routeMap from "@/constants/route-map";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import { StatusPageLayout } from "@/components/layouts/status-page-layout";
import { StatusIcon } from "@/components/layouts/status-icon";
import { useRecheckBot } from "@/hooks/use-recheck-bot";
import { getErrorCode, getErrorMessage } from "@/lib/api-error";
import { ServerContext } from "../server-context";

export default function BotMissingPage() {
  const { serverId } = use(ServerContext);
  const { mutate: recheck, isPending, error } = useRecheckBot(serverId);

  const handleFocus = useEffectEvent((focused: boolean) => {
    if (focused && !isPending) recheck();
  });
  useEffect(
    () => focusManager.subscribe((focused) => handleFocus(focused)),
    [],
  );

  useEffect(() => {
    sendGAEvent("event", "bot_missing_view");
  }, []);

  return (
    <StatusPageLayout
      icon={
        <StatusIcon
          icon={<Bot />}
          badge={<Plus />}
          badgeClassName="bg-primary text-primary-foreground"
        />
      }
      title="봇을 초대해 주세요"
      description={
        <>
          초대를 마치고 이 화면으로 돌아오면
          <br />
          알림을 등록할 수 있습니다.
        </>
      }
      footer={
        <p className="text-sm text-muted-foreground">
          초대했는데도 넘어가지 않는다면 봇의 ‘채널 보기’ 권한이 꺼져 있을 수
          있습니다. 서버 설정에서 권한을 확인해 주세요. 그래도 안 되면{" "}
          <Link
            href={routeMap.REDIRECTS.SUPPORT_SERVER}
            target="_blank"
            rel="noopener noreferrer"
            className="text-primary underline"
          >
            서포트 서버
          </Link>
          에 문의해 주세요.
        </p>
      }
    >
      <LinkButton
        href={routeMap.REDIRECTS.INVITE_TO_SERVER(serverId)}
        target="_blank"
        size="lg"
        className="w-full group"
      >
        <ExternalLink className="w-5 h-5 mr-2" />봇 초대하기
      </LinkButton>
      <Button
        variant="outline"
        size="lg"
        className="w-full hover:bg-transparent hover:text-foreground text-muted-foreground"
        disabled={isPending}
        onClick={() => recheck()}
      >
        {isPending ? (
          <Loader2 className="w-4 h-4 mr-2 animate-spin" />
        ) : (
          <RefreshCcw className="w-4 h-4 mr-2" />
        )}
        {isPending ? "확인하는 중" : "초대 확인하기"}
      </Button>
      <p
        role="status"
        className="text-sm text-muted-foreground break-keep empty:hidden"
      >
        {error &&
          (getErrorCode(error) === "BOT_NOT_JOINED"
            ? "아직 봇이 서버에 들어오지 않았습니다. 디스코드에서 승인까지 마쳐 주세요."
            : getErrorMessage(error))}
      </p>
    </StatusPageLayout>
  );
}
