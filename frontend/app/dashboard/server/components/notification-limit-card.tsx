"use client";

import { use, useId } from "react";
import { useQuery } from "@tanstack/react-query";
import { motion } from "motion/react";
import { AlertTriangle, RefreshCw } from "lucide-react";
import { Card } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { Skeleton } from "@/components/ui/skeleton";
import { useSyncSlots } from "@/hooks/use-sync-slots";
import { cn } from "@/lib/utils";
import { notificationQueries } from "@/queries/notifications";
import type { SlotUsage } from "@/types/api";
import MutationAlert from "./mutation-alert";
import { ServerContext } from "../server-context";
import PaymentSection from "./payment-section";

const MAX_SEGMENTS = 15;

interface NotificationLimitCardProps {
  serverName?: string;
  slots?: SlotUsage;
}

export default function NotificationLimitCard({
  serverName,
  slots,
}: NotificationLimitCardProps) {
  const overCount = slots
    ? Math.max(0, slots.currentCount - slots.maxLimit)
    : 0;

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: 0.05, duration: 0.4 }}
    >
      <Card className="gap-0 border-border bg-card py-0">
        <PaymentSection serverName={serverName} maxLimit={slots?.maxLimit} />
        <div className="grid border-t border-border md:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
          <SlotSection slots={slots} />
          <DeliverySection overCount={overCount} />
        </div>
      </Card>
    </motion.div>
  );
}

function SlotSection({ slots }: { slots?: SlotUsage }) {
  const titleId = useId();
  const { serverId } = use(ServerContext);

  return (
    <section aria-labelledby={titleId} className="p-6">
      <h2 id={titleId} className="text-sm text-muted-foreground">
        알림 슬롯
      </h2>
      {slots ? (
        <SlotMeter slots={slots} labelledBy={titleId} />
      ) : (
        <>
          <Skeleton className="mt-2 h-10 w-36" />
          <Skeleton className="mt-4 h-2 w-full rounded-full" />
          <Skeleton className="mt-3 h-5 w-44" />
        </>
      )}
      <SlotSync key={serverId} currentCount={slots?.currentCount} />
    </section>
  );
}

function SlotMeter({
  slots: { currentCount, maxLimit },
  labelledBy,
}: {
  slots: SlotUsage;
  labelledBy: string;
}) {
  const remaining = maxLimit - currentCount;
  const fillClassName =
    remaining < 0
      ? "bg-destructive"
      : remaining === 0
        ? "bg-amber-500"
        : "bg-primary";

  return (
    <>
      <p className="mt-2 flex items-baseline gap-2 tabular-nums">
        <span className="text-4xl font-bold">{currentCount}</span>
        <span className="text-muted-foreground">/ {maxLimit}개 사용 중</span>
      </p>
      <div
        role="meter"
        aria-labelledby={labelledBy}
        aria-valuemin={0}
        aria-valuemax={maxLimit}
        aria-valuenow={Math.min(currentCount, maxLimit)}
        aria-valuetext={`${maxLimit}개 중 ${currentCount}개 사용 중`}
        className="mt-4 flex gap-1"
      >
        {maxLimit <= MAX_SEGMENTS ? (
          Array.from({ length: maxLimit }, (_, index) => (
            <span
              key={index}
              className={cn(
                "h-2 flex-1 rounded-full transition-colors",
                index < currentCount ? fillClassName : "bg-primary/20",
              )}
            />
          ))
        ) : (
          <Progress
            aria-hidden
            value={Math.min(100, (currentCount / maxLimit) * 100)}
            className={cn(
              remaining < 0 && "[&>div]:bg-destructive",
              remaining === 0 && "[&>div]:bg-amber-500",
            )}
          />
        )}
      </div>
      <p
        className={cn(
          "mt-3 text-sm",
          remaining < 0
            ? "text-rose-400"
            : remaining === 0
              ? "text-amber-500"
              : "text-muted-foreground",
        )}
      >
        {remaining < 0
          ? `슬롯을 ${-remaining}개 초과했습니다.`
          : remaining === 0
            ? "슬롯을 모두 사용했습니다."
            : `${remaining}개 더 등록할 수 있습니다.`}
      </p>
    </>
  );
}

function SlotSync({ currentCount }: { currentCount?: number }) {
  const { serverId } = use(ServerContext);
  const syncSlots = useSyncSlots(serverId);
  const {
    data: notifications,
    isSuccess,
    isFetching,
  } = useQuery(notificationQueries.listByGuildId(serverId));

  const actualCount = Array.isArray(notifications)
    ? notifications.length
    : undefined;
  const isMismatched =
    isSuccess &&
    !isFetching &&
    currentCount !== undefined &&
    actualCount !== undefined &&
    actualCount !== currentCount;
  const successMessage =
    syncSlots.data &&
    (syncSlots.data.current_count === syncSlots.data.previous_count
      ? "슬롯 개수가 이미 실제 알림 수와 같습니다."
      : `사용 중인 슬롯을 ${syncSlots.data.previous_count}개에서 ${syncSlots.data.current_count}개로 갱신했습니다.`);

  return (
    <>
      {(isMismatched || syncSlots.isPending) && (
        <p className="mt-3 text-sm text-muted-foreground">
          실제 등록된 알림은 {actualCount}개입니다. 사용 중인 슬롯 수를 맞춰
          주세요.{" "}
          <button
            type="button"
            onClick={() => syncSlots.mutate()}
            disabled={syncSlots.isPending}
            className="cursor-pointer whitespace-nowrap text-primary underline disabled:cursor-not-allowed disabled:opacity-50"
          >
            <RefreshCw
              className={cn(
                "mr-1 inline-block size-3.5 align-[-0.125em]",
                syncSlots.isPending && "animate-spin",
              )}
            />
            개수 맞추기
          </button>
        </p>
      )}
      <MutationAlert
        error={syncSlots.error}
        isSuccess={syncSlots.isSuccess}
        errorTitle="사용 중인 슬롯 수를 맞추지 못했습니다"
        successMessage={successMessage}
        onClose={syncSlots.reset}
        className="mt-3"
      />
    </>
  );
}

function DeliverySection({ overCount }: { overCount: number }) {
  const titleId = useId();

  return (
    <section
      aria-labelledby={titleId}
      className="border-t border-border p-6 md:border-t-0 md:border-l"
    >
      <h2 id={titleId} className="text-sm text-muted-foreground">
        알림 전송
      </h2>
      {overCount > 0 ? (
        <div role="alert" className="mt-2">
          <p className="flex items-center gap-2 text-lg font-semibold text-rose-400">
            <AlertTriangle className="size-5 shrink-0" />
            모든 알림이 전송되지 않습니다
          </p>
          <p className="mt-2 text-sm text-muted-foreground">
            알림을 {overCount}개 이상 삭제하거나 슬롯을 늘리면 다시 전송됩니다.
            그 전에는 알림을 추가하거나 수정할 수 없습니다.
          </p>
        </div>
      ) : (
        <DeliveryCounts />
      )}
    </section>
  );
}

function DeliveryCounts() {
  const { serverId } = use(ServerContext);
  const { data, isPending } = useQuery(
    notificationQueries.listByGuildId(serverId),
  );

  if (isPending) {
    return (
      <div className="mt-3 space-y-2.5">
        <Skeleton className="h-5 w-full" />
        <Skeleton className="h-5 w-full" />
        <Skeleton className="h-5 w-full" />
      </div>
    );
  }

  if (!Array.isArray(data)) {
    return (
      <p className="mt-3 text-sm text-muted-foreground">
        알림 목록을 불러오지 못해 표시할 수 없습니다.
      </p>
    );
  }

  const pausedCount = data.filter((n) => n.disable_notification).length;
  const failedCount = data.filter(
    (n) => n.last_noti_at && n.last_noti_status !== "SUCCESS",
  ).length;

  return (
    <dl className="mt-3 space-y-2.5 text-sm">
      <DeliveryCount label="켜진 알림" count={data.length - pausedCount} />
      <DeliveryCount label="일시 중지" count={pausedCount} />
      <DeliveryCount
        label="최근 전송 실패"
        count={failedCount}
        className={failedCount > 0 ? "text-rose-400" : undefined}
      />
    </dl>
  );
}

function DeliveryCount({
  label,
  count,
  className,
}: {
  label: string;
  count: number;
  className?: string;
}) {
  return (
    <div className={cn("flex justify-between gap-4", className)}>
      <dt>{label}</dt>
      <dd className="font-semibold tabular-nums">{count}개</dd>
    </div>
  );
}
