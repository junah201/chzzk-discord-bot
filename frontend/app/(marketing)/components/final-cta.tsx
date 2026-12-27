import { ArrowRight } from "lucide-react";
import { LinkButton } from "@/components/ui/link-button";
import routeMap from "@/constants/route-map";
import Reveal from "./reveal";

export function FinalCta() {
  return (
    <section className="relative border-t border-border py-16 sm:py-24">
      <div className="container mx-auto px-4 sm:px-6 lg:px-8">
        <Reveal className="mx-auto max-w-7xl break-keep">
          <h2 className="text-4xl leading-[1.15] font-bold tracking-tight text-balance sm:text-5xl">
            다음 방송부터 디스코드로 알리세요
          </h2>
          <p className="mt-5 text-lg text-balance text-muted-foreground">
            내 방송도, 좋아하는 스트리머의 방송도 등록할 수 있습니다.
          </p>
          <LinkButton
            href={routeMap.DASHBOARD.HOME}
            size="lg"
            className="mt-8 w-full sm:w-auto"
          >
            방송 알림 설정하기
            <ArrowRight className="size-5 transition-transform group-hover:translate-x-1" />
          </LinkButton>
        </Reveal>
      </div>
    </section>
  );
}
