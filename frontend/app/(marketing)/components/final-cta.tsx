import { ArrowRight } from "lucide-react";
import { LinkButton } from "@/components/ui/link-button";
import routeMap from "@/constants/route-map";
import Reveal from "./reveal";

export function FinalCta() {
  return (
    <section className="relative border-t border-border py-16 sm:py-24">
      <div className="container mx-auto px-4 sm:px-6 lg:px-8">
        <Reveal className="mx-auto flex max-w-7xl flex-col gap-8 break-keep md:flex-row md:items-end md:justify-between">
          <div>
            <h2 className="text-4xl leading-[1.15] font-bold tracking-tight sm:text-5xl">
              다음 방송부터
              <br />
              <span className="text-primary">디스코드로 알리세요</span>
            </h2>
            <p className="mt-5 text-lg text-muted-foreground">
              내 방송도, 좋아하는 스트리머의 방송도 치지직 채널만 등록하면
              됩니다.
            </p>
          </div>
          <LinkButton
            href={routeMap.DASHBOARD.HOME}
            size="lg"
            className="w-full shrink-0 md:w-auto"
          >
            방송 알림 설정하기
            <ArrowRight className="size-5 transition-transform group-hover:translate-x-1" />
          </LinkButton>
        </Reveal>
      </div>
    </section>
  );
}
