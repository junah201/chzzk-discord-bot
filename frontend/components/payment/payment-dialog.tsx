"use client";

import { useEffect, useEffectEvent, useId, useState } from "react";
import { sendGAEvent } from "@next/third-parties/google";
import { useQuery } from "@tanstack/react-query";
import { Loader2 } from "lucide-react";
import MutationAlert from "@/app/dashboard/server/components/mutation-alert";
import CopyButton from "@/components/copy-button";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { LinkButton } from "@/components/ui/link-button";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  BANK_ACCOUNT,
  formatPrice,
  MAX_DEPOSITOR_NAME_LENGTH,
  MONTHLY_SUB,
  PRODUCTS,
  type ProductType,
} from "@/constants/payment";
import routeMap from "@/constants/route-map";
import { SUBSCRIPTION_SLOT_LIMIT } from "@/constants/slots";
import { useCreatePaymentRequest, useGuildStatus } from "@/hooks/use-payments";
import { getErrorCode, getErrorMessage } from "@/lib/api-error";
import { cn } from "@/lib/utils";
import { discordQueries } from "@/queries/discord";

interface PaymentDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  /** 없으면 결제할 서버를 먼저 고릅니다. */
  server?: { id: string; name: string };
  initialProduct?: ProductType;
}

export default function PaymentDialog({
  open,
  onOpenChange,
  ...props
}: PaymentDialogProps) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[calc(100dvh-2rem)] overflow-y-auto break-keep sm:max-w-md">
        <PaymentFlow {...props} onClose={() => onOpenChange(false)} />
      </DialogContent>
    </Dialog>
  );
}

function PaymentFlow({
  server,
  initialProduct,
  onClose,
}: Pick<PaymentDialogProps, "server" | "initialProduct"> & {
  onClose: () => void;
}) {
  const [step, setStep] = useState<"product" | "deposit" | "done">("product");
  const [selectedServer, setSelectedServer] = useState(server);
  const [product, setProduct] = useState<ProductType>(
    initialProduct ?? "SLOT_10",
  );
  const [depositorName, setDepositorName] = useState("");
  const depositorId = useId();
  const serverId = selectedServer?.id ?? null;

  const status = useGuildStatus(serverId);
  const createRequest = useCreatePaymentRequest(serverId);

  const isSubscribed = status.data?.max_limit === SUBSCRIPTION_SLOT_LIMIT;
  const productType = isSubscribed ? MONTHLY_SUB : product;
  const selected = PRODUCTS.find((item) => item.type === productType)!;
  const isPending = status.data?.payment_request?.status === "PENDING";

  const reportOpen = useEffectEvent(() => {
    sendGAEvent("event", "payment_open", { product_type: initialProduct });
  });
  useEffect(() => reportOpen(), []);

  if (step === "done") {
    return (
      <>
        <DialogHeader>
          <DialogTitle>결제를 신청했습니다</DialogTitle>
          <DialogDescription>
            관리자가 입금을 확인하면 ‘{selectedServer?.name}’에 바로 적용됩니다.
            진행 상태는 서버 페이지에서 볼 수 있습니다.
          </DialogDescription>
        </DialogHeader>
        <DialogFooter>
          <LinkButton size="sm" href={routeMap.DASHBOARD.SERVER(serverId!)}>
            서버 페이지로 이동
          </LinkButton>
        </DialogFooter>
      </>
    );
  }

  if (step === "deposit") {
    return (
      <form
        className="grid gap-4"
        onSubmit={(e) => {
          e.preventDefault();
          createRequest.mutate(
            {
              product_type: productType,
              depositor_name: depositorName.trim(),
            },
            { onSuccess: () => (server ? onClose() : setStep("done")) },
          );
        }}
      >
        <DialogHeader>
          <DialogTitle>입금 안내</DialogTitle>
          <DialogDescription>
            적용할 서버: {selectedServer?.name}
          </DialogDescription>
        </DialogHeader>
        <div className="flex justify-between gap-4">
          <span>{selected.name}</span>
          <strong className="tabular-nums">
            {formatPrice(selected.amount)}
          </strong>
        </div>
        <div className="flex items-center justify-between gap-3 rounded-lg border border-border bg-card p-4">
          <div className="min-w-0">
            <p className="text-xs text-muted-foreground">
              {BANK_ACCOUNT.bank} · 예금주 {BANK_ACCOUNT.holder}
            </p>
            <p className="mt-0.5 font-bold tabular-nums">
              {BANK_ACCOUNT.number}
            </p>
          </div>
          <CopyButton
            value={BANK_ACCOUNT.number}
            label="계좌번호 복사"
            className="shrink-0 gap-1.5 rounded-md border border-border px-3 py-1.5 text-xs hover:border-primary hover:text-primary"
            iconClassName="size-3.5"
          >
            복사
          </CopyButton>
        </div>
        <div className="grid gap-2">
          <Label htmlFor={depositorId}>입금자명</Label>
          <Input
            id={depositorId}
            required
            maxLength={MAX_DEPOSITOR_NAME_LENGTH}
            pattern=".*\S.*"
            title="입금자명을 입력해 주세요."
            autoComplete="off"
            placeholder="입금할 때 쓴 이름"
            value={depositorName}
            onChange={(e) => setDepositorName(e.target.value)}
          />
        </div>
        <p className="text-xs leading-relaxed text-muted-foreground">
          위 계좌로 입금한 뒤 ‘입금했어요’를 눌러 주세요. 현금영수증이 필요하면
          입금하기 전에{" "}
          <a
            href={routeMap.REDIRECTS.SUPPORT_SERVER}
            target="_blank"
            rel="noopener noreferrer"
            className="text-primary underline"
          >
            서포트 서버
          </a>
          로 문의해 주세요.
        </p>
        <MutationAlert
          error={createRequest.error}
          errorTitle="결제를 신청하지 못했습니다"
          onClose={createRequest.reset}
        />
        <DialogFooter>
          <Button
            type="button"
            variant="secondary"
            size="sm"
            disabled={createRequest.isPending}
            onClick={() => {
              createRequest.reset();
              setStep("product");
            }}
          >
            이전
          </Button>
          <Button type="submit" size="sm" disabled={createRequest.isPending}>
            {createRequest.isPending && (
              <Loader2 className="size-4 animate-spin" />
            )}
            입금했어요
          </Button>
        </DialogFooter>
      </form>
    );
  }

  return (
    <form
      className="grid gap-4"
      onSubmit={(e) => {
        e.preventDefault();
        sendGAEvent("event", "payment_deposit_view", {
          product_type: productType,
        });
        setStep("deposit");
      }}
    >
      <DialogHeader>
        <DialogTitle>상품 선택</DialogTitle>
        <DialogDescription>
          {server
            ? `적용할 서버: ${server.name}`
            : "결제를 적용할 서버와 상품을 골라 주세요."}
        </DialogDescription>
      </DialogHeader>
      {!server && (
        <ServerSelect value={serverId} onChange={setSelectedServer} />
      )}
      <fieldset className="grid gap-2">
        <legend className="sr-only">상품</legend>
        {PRODUCTS.map((item) => {
          const disabled = isSubscribed && item.type !== MONTHLY_SUB;
          return (
            <label
              key={item.type}
              className={cn(
                "flex cursor-pointer items-center gap-3 rounded-lg border border-border bg-card p-3.5 transition-colors has-checked:border-primary has-focus-visible:ring-2 has-focus-visible:ring-ring",
                disabled && "cursor-not-allowed opacity-50",
              )}
            >
              <input
                type="radio"
                name="product"
                value={item.type}
                checked={productType === item.type}
                disabled={disabled}
                onChange={() => setProduct(item.type)}
                className="size-4 shrink-0 accent-primary outline-none"
              />
              <span className="min-w-0 flex-1">
                <span className="block text-sm font-medium">{item.name}</span>
                <span className="block text-xs text-muted-foreground">
                  {item.description}
                </span>
              </span>
              <strong className="shrink-0 text-sm tabular-nums">
                {formatPrice(item.amount)}
              </strong>
            </label>
          );
        })}
      </fieldset>
      {isSubscribed && (
        <p className="text-xs text-muted-foreground">
          구독 중에는 슬롯을 따로 살 수 없습니다. 구독을 결제하면 남은 기간에 한
          달이 더해집니다.
        </p>
      )}
      <div role="status" className="text-sm empty:hidden">
        {isPending &&
          "이 서버에는 입금을 확인하고 있는 신청이 있습니다. 확인이 끝난 뒤 다시 신청해 주세요."}
        {status.error && serverId && (
          <ServerStatusError error={status.error} serverId={serverId} />
        )}
      </div>
      <DialogFooter>
        <Button
          type="submit"
          size="sm"
          disabled={!status.isSuccess || status.isFetching || isPending}
        >
          {status.isFetching && <Loader2 className="size-4 animate-spin" />}
          다음
        </Button>
      </DialogFooter>
    </form>
  );
}

function ServerStatusError({
  error,
  serverId,
}: {
  error: unknown;
  serverId: string;
}) {
  if (getErrorCode(error) !== "BOT_NOT_JOINED") {
    return <span className="text-rose-400">{getErrorMessage(error)}</span>;
  }
  return (
    <>
      이 서버에는 치직 봇이 없습니다.{" "}
      <a
        href={routeMap.REDIRECTS.INVITE_TO_SERVER(serverId)}
        target="_blank"
        rel="noopener noreferrer"
        className="text-primary underline"
      >
        봇을 초대
      </a>
      한 뒤 이 화면으로 돌아오면 다시 확인합니다.
    </>
  );
}

function ServerSelect({
  value,
  onChange,
}: {
  value: string | null;
  onChange: (server: { id: string; name: string }) => void;
}) {
  const id = useId();
  const { data: guilds, error } = useQuery(discordQueries.guilds());

  return (
    <div className="grid gap-2">
      <Label htmlFor={id}>적용할 서버</Label>
      <Select
        value={value ?? ""}
        onValueChange={(guildId) => {
          const guild = guilds?.find((item) => item.id === guildId);
          if (guild) onChange({ id: guild.id, name: guild.name });
        }}
        disabled={!guilds?.length}
      >
        <SelectTrigger id={id} className="w-full">
          <SelectValue
            placeholder={
              guilds || error ? "서버를 선택하세요" : "서버를 불러오는 중입니다"
            }
          />
        </SelectTrigger>
        <SelectContent>
          {guilds?.map((guild) => (
            <SelectItem key={guild.id} value={guild.id}>
              {guild.name}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
      {error && (
        <p role="alert" className="text-sm text-rose-400">
          {getErrorMessage(error)}
        </p>
      )}
      {guilds?.length === 0 && (
        <p className="text-sm text-muted-foreground">
          관리자 권한이 있는 디스코드 서버가 없습니다.
        </p>
      )}
    </div>
  );
}
