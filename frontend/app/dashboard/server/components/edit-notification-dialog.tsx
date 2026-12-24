"use client";

import { useState } from "react";
import { Edit2, Loader2 } from "lucide-react";
import { useForm } from "react-hook-form";

import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { useNotificationActions } from "@/hooks/use-notifications";
import { getErrorCode } from "@/lib/api-error";
import { toHexEmbedColor } from "@/lib/discord";
import { Notification } from "@/types/api";
import { NotificationSettingsFields } from "./notification-form";
import NotificationPreviewPanel from "./notification-preview-panel";
import MutationAlert, {
  Feedback,
  getNotificationLabel,
} from "./mutation-alert";

interface EditNotificationDialogProps {
  notification: Notification;
  disabled?: boolean;
  onFeedback?: (feedback: Feedback) => void;
  open?: boolean;
  onOpenChange?: (open: boolean) => void;
  onCloseAutoFocus?: (event: Event) => void;
}

export default function EditNotificationDialog({
  notification,
  disabled,
  onFeedback,
  open: controlledOpen,
  onOpenChange,
  onCloseAutoFocus,
}: EditNotificationDialogProps) {
  const [internalOpen, setInternalOpen] = useState(false);
  const open = controlledOpen ?? internalOpen;
  const setOpen = onOpenChange ?? setInternalOpen;
  const { update } = useNotificationActions(notification.guild_id);

  const getDefaultValues = () => ({
    chzzk_id: notification.chzzk_id,
    channel_id: notification.channel_id,
    guild_id: notification.guild_id,
    custom_message: notification.custom_message || "",
    webhook_url: notification.webhook_url || "",
    embed_color: toHexEmbedColor(notification.embed_color || ""),
    auto_crosspost: notification.auto_crosspost || false,
    disable_embed: notification.disable_embed || false,
    disable_tag: notification.disable_tag || false,
    disable_button: notification.disable_button || false,
    disable_notification: notification.disable_notification || false,
  });

  const { control, handleSubmit, reset, setValue } = useForm({
    defaultValues: getDefaultValues(),
  });

  const clearSubscriberSettings = () => {
    setValue("webhook_url", "");
    setValue("embed_color", "");
    setValue("auto_crosspost", false);
    update.reset();
  };

  // 열 때마다 저장된 설정으로 되돌려, 취소한 입력이 남지 않게 함
  const handleOpenChange = (nextOpen: boolean) => {
    if (nextOpen) {
      reset(getDefaultValues());
      update.reset();
    }
    setOpen(nextOpen);
  };

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      {controlledOpen === undefined && (
        <DialogTrigger asChild>
          <Button
            size="sm"
            variant="outline"
            disabled={disabled}
            className="h-8 gap-1.5 hover:bg-secondary hover:text-foreground"
          >
            {update.isPending ? (
              <Loader2 className="w-3.5 h-3.5 animate-spin" />
            ) : (
              <Edit2 className="w-3.5 h-3.5" />
            )}
            <span className="text-xs font-medium">수정</span>
          </Button>
        </DialogTrigger>
      )}
      <DialogContent
        onCloseAutoFocus={onCloseAutoFocus}
        className="@container max-h-[90vh] overflow-y-auto sm:max-w-2xl lg:max-w-6xl"
      >
        <DialogHeader>
          <DialogTitle>알림 설정 수정</DialogTitle>
          <DialogDescription>저장된 알림 설정을 변경합니다.</DialogDescription>
        </DialogHeader>

        <form
          noValidate
          onSubmit={handleSubmit((data) =>
            update.mutate(data, {
              onSuccess: () => {
                setOpen(false);
                onFeedback?.({
                  variant: "success",
                  title: `${getNotificationLabel(notification)} 알림을 수정했습니다.`,
                });
              },
            }),
          )}
          className="flex flex-col gap-4"
        >
          <div className="grid grid-cols-[minmax(0,1fr)] gap-8 py-4 @5xl:grid-cols-[minmax(0,1fr)_minmax(0,26rem)]">
            <NotificationSettingsFields control={control} />
            <div className="@5xl:sticky @5xl:top-0 @5xl:self-start">
              <NotificationPreviewPanel
                control={control}
                chzzkName={notification.chzzk_name}
                chzzkImageUrl={notification.chzzk_image_url}
              />
            </div>
          </div>

          <MutationAlert
            error={update.error}
            errorTitle="알림 설정을 저장하지 못했습니다"
            onClose={update.reset}
            action={
              getErrorCode(update.error) === "SUBSCRIPTION_REQUIRED" && (
                <Button
                  type="button"
                  size="sm"
                  variant="outline"
                  className="mt-2 h-8"
                  onClick={clearSubscriberSettings}
                >
                  해당 항목 비우기
                </Button>
              )
            }
          />

          <div className="flex justify-end gap-2">
            <Button
              type="button"
              variant="outline"
              onClick={() => setOpen(false)}
              disabled={update.isPending}
            >
              취소
            </Button>
            <Button type="submit" disabled={update.isPending}>
              {update.isPending && (
                <Loader2 className="mr-2 h-4 w-4 animate-spin" />
              )}
              변경사항 저장
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}
