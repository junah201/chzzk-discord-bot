"use client";

import { useRef, useState } from "react";
import { Edit2, Loader2, MoreHorizontal, Send, Trash2 } from "lucide-react";

import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import type { Notification } from "@/types/api";
import DeleteNotificationDialog from "./delete-notification-dialog";
import EditNotificationDialog from "./edit-notification-dialog";
import { Feedback, getNotificationLabel } from "./mutation-alert";

interface NotificationActionsMenuProps {
  notification: Notification;
  isTesting: boolean;
  isOverLimit: boolean;
  onTest: () => void;
  onFeedback: (feedback: Feedback) => void;
}

export default function NotificationActionsMenu({
  notification,
  isTesting,
  isOverLimit,
  onTest,
  onFeedback,
}: NotificationActionsMenuProps) {
  const triggerRef = useRef<HTMLButtonElement>(null);
  const [dialog, setDialog] = useState<"edit" | "delete" | null>(null);
  const [isOpen, setIsOpen] = useState(false);
  const [openCount, setOpenCount] = useState(0);

  const openDialog = (next: "edit" | "delete") => {
    setDialog(next);
    setIsOpen(true);
    setOpenCount((count) => count + 1);
  };

  const dialogProps = {
    notification,
    onFeedback,
    open: isOpen,
    onOpenChange: setIsOpen,
    onCloseAutoFocus: (event: Event) => {
      event.preventDefault();
      triggerRef.current?.focus();
    },
  };

  return (
    <>
      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <Button
            ref={triggerRef}
            size="icon"
            variant="ghost"
            aria-label={`${getNotificationLabel(notification)} 알림 메뉴`}
          >
            {isTesting ? (
              <Loader2 className="size-5 animate-spin" />
            ) : (
              <MoreHorizontal className="size-5" />
            )}
          </Button>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end">
          <DropdownMenuItem
            className="py-2.5"
            disabled={isTesting}
            onSelect={onTest}
          >
            <Send className="text-current" />
            테스트 알림 보내기
          </DropdownMenuItem>
          <DropdownMenuItem
            className="py-2.5"
            disabled={isOverLimit}
            onSelect={() => openDialog("edit")}
          >
            <Edit2 className="text-current" />
            수정
          </DropdownMenuItem>
          <DropdownMenuItem
            className="py-2.5"
            variant="destructive"
            onSelect={() => openDialog("delete")}
          >
            <Trash2 />
            삭제
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>
      {dialog === "edit" && (
        <EditNotificationDialog key={openCount} {...dialogProps} />
      )}
      {dialog === "delete" && (
        <DeleteNotificationDialog key={openCount} {...dialogProps} />
      )}
    </>
  );
}
