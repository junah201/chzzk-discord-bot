"use client";

import { useEffect, useState, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import PaymentDialog from "@/components/payment/payment-dialog";
import { Button, type ButtonProps } from "@/components/ui/button";
import { ACCESS_TOKEN } from "@/constants/cookies";
import { PRODUCTS } from "@/constants/payment";
import routeMap from "@/constants/route-map";
import { saveLoginReturnPath } from "@/hooks/use-auth";
import { getCookie } from "@/lib/cookie";

const CHECKOUT_PARAM = "checkout";

interface CheckoutButtonProps {
  planId: string;
  variant?: ButtonProps["variant"];
  className?: string;
  children?: ReactNode;
}

function findProduct(planId: string) {
  return PRODUCTS.find((product) => product.planId === planId)?.type;
}

export default function CheckoutButton({
  planId,
  variant,
  className,
  children = "결제하기",
}: CheckoutButtonProps) {
  const router = useRouter();
  const [open, setOpen] = useState(false);

  const handleClick = () => {
    if (getCookie(ACCESS_TOKEN.key)) {
      setOpen(true);
      return;
    }
    saveLoginReturnPath(`${routeMap.PRICING}?${CHECKOUT_PARAM}=${planId}`);
    router.push(routeMap.AUTH.LOGIN);
  };

  return (
    <>
      <Button onClick={handleClick} variant={variant} className={className}>
        {children}
      </Button>
      <PaymentDialog
        open={open}
        onOpenChange={setOpen}
        initialProduct={findProduct(planId)}
      />
    </>
  );
}

/** 로그인하고 돌아왔을 때 고르던 상품으로 결제 창을 다시 엽니다. */
export function CheckoutResume() {
  const [planId, setPlanId] = useState<string | null>(null);

  useEffect(() => {
    const url = new URL(window.location.href);
    const requested = url.searchParams.get(CHECKOUT_PARAM);
    if (!requested) return;
    url.searchParams.delete(CHECKOUT_PARAM);
    window.history.replaceState(null, "", url);
    if (findProduct(requested) && getCookie(ACCESS_TOKEN.key)) {
      // eslint-disable-next-line react-hooks/set-state-in-effect -- 정적 페이지라 주소는 마운트 후에만 읽을 수 있음
      setPlanId(requested);
    }
  }, []);

  return (
    <PaymentDialog
      open={planId !== null}
      onOpenChange={() => setPlanId(null)}
      initialProduct={planId ? findProduct(planId) : undefined}
    />
  );
}
