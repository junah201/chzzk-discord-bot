"use client";

import { motion } from "motion/react";
import { revealProps } from "../components/reveal";
import { ArrowRight, Check } from "lucide-react";
import CheckoutButton from "@/components/payment/checkout-button";
import { Card } from "@/components/ui/card";
import { LinkButton } from "@/components/ui/link-button";
import routeMap from "@/constants/route-map";
import { cn } from "@/lib/utils";
import type { pricingPlans } from "./pricing-plans";

const checkoutLabels = {
  "slot-5": "슬롯 5개 신청하기",
  "slot-10": "슬롯 10개 신청하기",
  subscription: "구독 신청하기",
};

interface PricingCardProps {
  plan: (typeof pricingPlans)[number];
  index: number;
}

export default function PricingCard({ plan, index }: PricingCardProps) {
  return (
    <motion.div {...revealProps(index * 0.05)} className="relative">
      <Card
        className={cn(
          "h-full gap-0 rounded-2xl p-6 sm:p-8",
          plan.isRecommended && "border-2 border-primary/50",
        )}
      >
        <div className="flex items-center justify-between gap-2">
          <h3 className="text-base font-semibold text-foreground break-keep">
            {plan.name}
          </h3>
          {plan.tag && (
            <span className="shrink-0 rounded-full bg-primary/15 px-2.5 py-0.5 text-xs font-medium text-primary">
              {plan.tag}
            </span>
          )}
        </div>

        <p className="mt-4 flex items-baseline gap-1.5">
          <span className="text-4xl font-bold tracking-tight text-foreground tabular-nums">
            {plan.price}
          </span>
          {plan.unit && (
            <span className="text-sm text-muted-foreground">/ {plan.unit}</span>
          )}
        </p>

        <p className="mt-3 text-sm text-muted-foreground break-keep">
          {plan.description}
        </p>

        <ul className="mt-6 mb-8 space-y-3 border-t border-border pt-6 text-sm text-muted-foreground">
          {plan.features.map((feature, idx) => (
            <li
              key={idx}
              className={cn(
                "flex items-start gap-2",
                idx === 0 && "font-medium text-foreground",
              )}
            >
              <Check className="mt-0.5 size-4 shrink-0 text-primary" />
              <span>{feature}</span>
            </li>
          ))}
        </ul>

        {plan.id === "free" ? (
          <LinkButton
            href={routeMap.REDIRECTS.INVITE}
            target="_blank"
            className="mt-auto border border-primary"
          >
            무료로 시작하기
            <ArrowRight className="size-4 transition-transform group-hover:translate-x-1" />
          </LinkButton>
        ) : (
          <CheckoutButton
            planId={plan.id}
            variant={plan.isRecommended ? "secondary" : "outline"}
            className="mt-auto"
          >
            {checkoutLabels[plan.id]}
          </CheckoutButton>
        )}
      </Card>
    </motion.div>
  );
}
