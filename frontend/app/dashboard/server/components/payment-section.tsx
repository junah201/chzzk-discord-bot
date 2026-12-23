"use client";

import { use, useState } from "react";
import { Receipt } from "lucide-react";
import OrderHistoryDialog from "@/components/payment/order-history-dialog";
import PaymentDialog from "@/components/payment/payment-dialog";
import { PolicyCallout } from "@/components/policy/policy-callout";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { formatPrice, getProductName } from "@/constants/payment";
import { DEFAULT_SLOT_LIMIT, SUBSCRIPTION_SLOT_LIMIT } from "@/constants/slots";
import { useGuildStatus } from "@/hooks/use-payments";
import { formatDate } from "@/lib/date";
import type { PaymentRequest } from "@/types/api";
import { ServerContext } from "../server-context";

interface PaymentSectionProps {
  serverName?: string;
  maxLimit?: number;
}

function getPlanName(maxLimit: number, isSubscribed: boolean) {
  if (isSubscribed) return "월 정기 구독";
  if (maxLimit === DEFAULT_SLOT_LIMIT) return "무료 플랜";
  return `슬롯 ${maxLimit}개 이용 중`;
}

export default function PaymentSection({
  serverName,
  maxLimit,
}: PaymentSectionProps) {
  const { serverId } = use(ServerContext);
  const [isPaymentOpen, setIsPaymentOpen] = useState(false);
  const [isHistoryOpen, setIsHistoryOpen] = useState(false);
  const { data: status, isPending } = useGuildStatus(serverId);
  const expiresAt = status?.subscription_expires_at;
  const paymentRequest = status?.payment_request;

  if (serverName === undefined || maxLimit === undefined) {
    return (
      <div className="p-6">
        <Skeleton className="h-7 w-32" />
        <Skeleton className="mt-1 h-5 w-60 max-w-full" />
      </div>
    );
  }

  return (
    <div className="p-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        {isPending ? (
          <div>
            <Skeleton className="h-7 w-32" />
            <Skeleton className="mt-1 h-5 w-60 max-w-full" />
          </div>
        ) : (
          <div>
            <p className="text-lg font-semibold">
              {getPlanName(maxLimit, Boolean(expiresAt))}
            </p>
            <p className="mt-1 text-sm text-muted-foreground">
              {expiresAt
                ? `${formatDate(expiresAt)}까지 이용할 수 있습니다.`
                : maxLimit === SUBSCRIPTION_SLOT_LIMIT
                  ? `알림을 ${maxLimit}개까지 등록할 수 있습니다.`
                  : "알림이 더 필요하면 슬롯을 추가하거나 구독해 보세요."}
            </p>
          </div>
        )}
        <div className="flex shrink-0 gap-2">
          <Button
            size="sm"
            disabled={paymentRequest?.status === "PENDING"}
            onClick={() => setIsPaymentOpen(true)}
          >
            {expiresAt ? "구독 연장" : "결제하기"}
          </Button>
          <Button
            variant="secondary"
            size="sm"
            onClick={() => setIsHistoryOpen(true)}
          >
            <Receipt className="size-4" />
            구매 내역
          </Button>
        </div>
      </div>
      <div role="status">
        {paymentRequest && <PaymentNotice request={paymentRequest} />}
      </div>
      <PaymentDialog
        open={isPaymentOpen}
        onOpenChange={setIsPaymentOpen}
        server={{ id: serverId, name: serverName }}
      />
      <OrderHistoryDialog
        open={isHistoryOpen}
        onOpenChange={setIsHistoryOpen}
        serverId={serverId}
      />
    </div>
  );
}

function PaymentNotice({ request }: { request: PaymentRequest }) {
  const product = `${getProductName(request.product_type)} · ${formatPrice(request.amount)}`;

  if (request.status === "PENDING") {
    return (
      <PolicyCallout title="입금 확인 중입니다" className="mt-4 mb-0">
        {product} · 관리자가 입금을 확인하면 바로 적용됩니다.
      </PolicyCallout>
    );
  }
  if (request.status === "APPROVED") {
    return (
      <PolicyCallout
        variant="success"
        title="결제가 적용되었습니다"
        className="mt-4 mb-0"
      >
        {product}
      </PolicyCallout>
    );
  }
  return (
    <PolicyCallout
      variant="warning"
      title="입금을 확인하지 못했습니다"
      className="mt-4 mb-0"
    >
      {product} · 입금자명과 금액을 확인한 뒤 다시 신청하거나 서포트 서버로
      문의해 주세요.
    </PolicyCallout>
  );
}
