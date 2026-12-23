"use client";

import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Skeleton } from "@/components/ui/skeleton";
import { formatPrice, getProductName, MONTHLY_SUB } from "@/constants/payment";
import { useGuildOrders } from "@/hooks/use-payments";
import { getErrorMessage } from "@/lib/api-error";
import { formatDate } from "@/lib/date";
import type { Order } from "@/types/api";

interface OrderHistoryDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  serverId: string;
}

function getOrderDetail(order: Order) {
  if (order.product_type === MONTHLY_SUB) {
    return order.period_end && `${formatDate(order.period_end)}까지`;
  }
  return `슬롯 ${order.previous_slot}개 → ${order.final_slot}개`;
}

export default function OrderHistoryDialog({
  open,
  onOpenChange,
  serverId,
}: OrderHistoryDialogProps) {
  const { data: orders, error } = useGuildOrders(serverId, open);

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[calc(100dvh-2rem)] overflow-y-auto sm:max-w-md">
        <DialogHeader>
          <DialogTitle>구매 내역</DialogTitle>
          <DialogDescription>
            이 서버에 적용된 결제만 표시됩니다.
          </DialogDescription>
        </DialogHeader>
        {orders ? (
          orders.length > 0 ? (
            <ul className="divide-y divide-border">
              {orders.map((order) => (
                <li
                  key={order.purchased_at}
                  className="flex justify-between gap-4 py-3.5"
                >
                  <div>
                    <p className="font-medium">
                      {getProductName(order.product_type)}
                    </p>
                    <p className="text-sm text-muted-foreground">
                      {getOrderDetail(order)}
                    </p>
                  </div>
                  <div className="shrink-0 text-right tabular-nums">
                    <p className="font-medium">{formatPrice(order.amount)}</p>
                    <p className="text-sm text-muted-foreground">
                      {formatDate(order.purchased_at)}
                    </p>
                  </div>
                </li>
              ))}
            </ul>
          ) : (
            <p className="py-8 text-center text-sm text-muted-foreground">
              아직 구매 내역이 없습니다.
            </p>
          )
        ) : error ? (
          <p role="alert" className="py-8 text-center text-sm text-rose-400">
            {getErrorMessage(error)}
          </p>
        ) : (
          <div className="space-y-3 py-2" aria-label="불러오는 중">
            <Skeleton className="h-12 w-full" />
            <Skeleton className="h-12 w-full" />
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
}
