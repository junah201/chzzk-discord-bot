"use client";

import { useState } from "react";
import { Receipt } from "lucide-react";
import OrderHistoryDialog from "@/components/payment/order-history-dialog";
import PaymentDialog from "@/components/payment/payment-dialog";
import { PolicyCallout } from "@/components/policy/policy-callout";
import { Button } from "@/components/ui/button";
import { formatPrice, getProductName } from "@/constants/payment";
import { useGuildStatus } from "@/hooks/use-payments";
import { formatDate } from "@/lib/date";
import type { PaymentRequest } from "@/types/api";

interface PaymentSectionProps {
  serverId: string;
  serverName: string;
}

export default function PaymentSection({
  serverId,
  serverName,
}: PaymentSectionProps) {
  const [isPaymentOpen, setIsPaymentOpen] = useState(false);
  const [isHistoryOpen, setIsHistoryOpen] = useState(false);
  const { data: status } = useGuildStatus(serverId);
  const expiresAt = status?.subscription_expires_at;
  const paymentRequest = status?.payment_request;

  return (
    <>
      <div role="status">
        {paymentRequest && <PaymentNotice request={paymentRequest} />}
      </div>
      <div className="mt-4 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <p className="text-sm text-muted-foreground">
          {expiresAt
            ? `구독 중 · ${formatDate(expiresAt)}까지`
            : "알림이 더 필요하면 슬롯을 추가하거나 구독해 보세요."}
        </p>
        <div className="flex shrink-0 gap-2">
          <Button
            variant="secondary"
            size="sm"
            onClick={() => setIsHistoryOpen(true)}
          >
            <Receipt className="size-4" />
            구매 내역
          </Button>
          <Button
            size="sm"
            disabled={paymentRequest?.status === "PENDING"}
            onClick={() => setIsPaymentOpen(true)}
          >
            {expiresAt ? "구독 연장" : "결제하기"}
          </Button>
        </div>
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
    </>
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
