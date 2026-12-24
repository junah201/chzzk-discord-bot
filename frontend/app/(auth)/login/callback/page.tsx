"use client";

import { Suspense, useEffect, useRef } from "react";
import { useSearchParams } from "next/navigation";
import Link from "next/link";
import { Home, Loader2, LogIn, UserRoundCheck, X } from "lucide-react";

import {
  reportLoginFailure,
  useAuth,
  type LoginFailure,
} from "@/hooks/use-auth";
import routeMap from "@/constants/route-map";

import { LinkButton } from "@/components/ui/link-button";
import { LogoCard } from "@/components/ui/logo-card";
import { StatusIcon } from "@/components/layouts/status-icon";
import { StatusPageLayout } from "@/components/layouts/status-page-layout";

export default function LoginCallbackPage() {
  return (
    <Suspense>
      <ClientLoginCallbackPage />
    </Suspense>
  );
}

function getLoginFailure(searchParams: URLSearchParams): LoginFailure | null {
  const error = searchParams.get("error");
  if (error === "access_denied") return "cancelled";
  if (error) return "oauth_error";
  if (!searchParams.get("code")) return "oauth_code_missing";
  return null;
}

function ClientLoginCallbackPage() {
  const searchParams = useSearchParams();
  const failure = getLoginFailure(searchParams);

  if (failure) {
    return <LoginFailed failure={failure} callback={searchParams.toString()} />;
  }
  return <VerifyingLogin />;
}

function LoginFailed({
  failure,
  callback,
}: {
  failure: LoginFailure;
  callback: string;
}) {
  useEffect(() => {
    reportLoginFailure(failure, callback);
  }, [failure, callback]);

  const cancelled = failure === "cancelled";

  return (
    <StatusPageLayout
      icon={
        <StatusIcon
          icon={<LogIn />}
          badge={<X />}
          glowClassName={cancelled ? "bg-zinc-500/20" : "bg-destructive/20"}
        />
      }
      title={cancelled ? "로그인을 취소했습니다" : "로그인하지 못했습니다"}
      description={
        cancelled ? (
          <p>
            치직을 이용하려면 디스코드 화면에서
            <br />
            권한을 승인해 주세요.
          </p>
        ) : (
          <p>
            디스코드에서 로그인 정보를 받지 못했습니다.
            <br />
            다시 로그인해 주세요.
          </p>
        )
      }
      footer={
        cancelled ? undefined : (
          <p className="text-sm text-muted-foreground">
            문제가 계속되면 <br className="sm:hidden" />
            <Link
              href={routeMap.REDIRECTS.SUPPORT_SERVER}
              target="_blank"
              rel="noopener noreferrer"
              className="text-primary underline hover:text-primary/80 transition-colors"
            >
              서포트 서버
            </Link>
            로 문의해 주세요.
          </p>
        )
      }
    >
      <LinkButton href={routeMap.AUTH.LOGIN} size="lg" className="w-full group">
        <LogIn className="w-5 h-5 mr-2" />
        다시 로그인하기
      </LinkButton>
      <LinkButton
        href={routeMap.HOME}
        variant="secondary"
        size="lg"
        className="w-full"
      >
        <Home className="w-5 h-5 mr-2" />
        홈으로 이동
      </LinkButton>
    </StatusPageLayout>
  );
}

function VerifyingLogin() {
  const searchParams = useSearchParams();
  const { verifySession } = useAuth();
  // Discord code는 한 번만 교환할 수 있으므로 같은 code로 다시 요청하지 않는다 (StrictMode 재실행 등)
  const verifiedCodeRef = useRef<string | null>(null);

  useEffect(() => {
    const code = searchParams.get("code");

    if (code && verifiedCodeRef.current !== code) {
      verifiedCodeRef.current = code;
      verifySession(code, searchParams.get("state"));
    }
  }, [searchParams, verifySession]);

  return (
    <StatusPageLayout
      icon={<LogoCard className="mx-auto mb-4" />}
      title="로그인 확인 중입니다"
      description={
        <>
          <UserRoundCheck className="w-5 h-5 inline" />
          디스코드에서 정보를 받아오고 있습니다
        </>
      }
      footer={
        <div className="bg-card/50 border border-border rounded-xl p-4">
          <p className="text-sm text-muted-foreground leading-relaxed">
            사용자의 정보를 안전하게 검증하고 있습니다.
            <br />
            잠시만 기다려주시면 자동으로 이동합니다.
          </p>
        </div>
      }
    >
      <div className="flex justify-center py-4">
        <Loader2 className="w-16 h-16 text-primary animate-spin" />
      </div>

      <LinkButton
        href={routeMap.HOME}
        variant="secondary"
        size="lg"
        className="w-full group border-primary/20 hover:bg-primary/5"
      >
        로그인 취소하기
      </LinkButton>

      <p className="text-sm text-muted-foreground text-center">
        화면이 멈춰있거나 반응이 없나요?{" "}
        <Link
          href={routeMap.AUTH.LOGIN}
          className="text-primary hover:text-primary/80 underline transition-colors"
        >
          다시 시도하기
        </Link>
      </p>
    </StatusPageLayout>
  );
}
