"use client";

import { use } from "react";
import { sendGAEvent } from "@next/third-parties/google";
import {
  NotificationSettingsFields,
  NotificationTargetFields,
} from "./notification-form";
import NotificationPreviewPanel from "./notification-preview-panel";
import MutationAlert, { Feedback } from "./mutation-alert";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { useForm } from "react-hook-form";
import { Button } from "@/components/ui/button";
import { useNotificationActions } from "@/hooks/use-notifications";
import { Loader2, Plus } from "lucide-react";
import { parseChzzkId } from "@/lib/urls";
import { ServerContext } from "../server-context";

interface AddNotificationDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  disabled?: boolean;
  onFeedback: (feedback: Feedback) => void;
}

export default function AddNotificationDialog({
  open,
  onOpenChange,
  disabled,
  onFeedback,
}: AddNotificationDialogProps) {
  const { serverId } = use(ServerContext);
  const { add } = useNotificationActions(serverId);
  // 실수로 창을 닫아도 입력한 내용이 남도록 폼 상태를 창 바깥에 둔다.
  const { control, handleSubmit, reset } = useForm({
    defaultValues: {
      chzzk_id: "",
      channel_id: "",
      guild_id: serverId,
      custom_message: "",
      webhook_url: "",
      embed_color: "",
      auto_crosspost: false,
      disable_embed: false,
      disable_tag: false,
      disable_button: false,
      disable_notification: false,
    },
  });

  const handleOpenChange = (nextOpen: boolean) => {
    if (add.isPending) return;
    if (nextOpen) add.reset();
    onOpenChange(nextOpen);
  };

  const reportInvalidFields = (errors: object) => {
    for (const field of Object.keys(errors)) {
      sendGAEvent("event", "notification_form_invalid", { field });
    }
  };

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogTrigger asChild>
        <Button size="sm" className="h-10 shrink-0" disabled={disabled}>
          <Plus className="size-4" />
          알림 추가
        </Button>
      </DialogTrigger>
      <DialogContent className="@container max-h-[90vh] overflow-y-auto sm:max-w-2xl lg:max-w-6xl">
        <DialogHeader>
          <DialogTitle>알림 추가</DialogTitle>
          <DialogDescription>
            치지직 채널과 알림을 받을 디스코드 채널을 등록합니다.
          </DialogDescription>
        </DialogHeader>

        <form
          noValidate
          onSubmit={handleSubmit((data) => {
            const chzzkId = parseChzzkId(data.chzzk_id);
            if (!chzzkId) return;

            add.mutate(
              { ...data, chzzk_id: chzzkId },
              {
                onSuccess: () => {
                  reset();
                  onOpenChange(false);
                  onFeedback({
                    variant: "success",
                    title: "알림을 추가했습니다.",
                    description: "테스트 알림을 보내 확인해 보세요.",
                  });
                },
              },
            );
          }, reportInvalidFields)}
          className="flex flex-col gap-4"
        >
          <div className="grid grid-cols-[minmax(0,1fr)] gap-8 py-4 @5xl:grid-cols-[minmax(0,1fr)_minmax(0,26rem)]">
            <div className="flex flex-col gap-4">
              <NotificationTargetFields control={control} />
              <NotificationSettingsFields control={control} />
            </div>
            <div className="@5xl:sticky @5xl:top-0 @5xl:self-start">
              <NotificationPreviewPanel control={control} />
            </div>
          </div>

          <MutationAlert
            error={add.error}
            errorTitle="알림을 추가하지 못했습니다"
            onClose={add.reset}
          />

          <div className="flex justify-end gap-2">
            <Button
              type="button"
              variant="outline"
              onClick={() => handleOpenChange(false)}
              disabled={add.isPending}
            >
              취소
            </Button>
            <Button type="submit" disabled={add.isPending}>
              {add.isPending && <Loader2 className="size-4 animate-spin" />}
              알림 추가
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}
