import { ChevronLeft, ChevronRight } from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

type PageItem = number | "start-ellipsis" | "end-ellipsis";

const range = (start: number, end: number) =>
  Array.from({ length: end - start + 1 }, (_, index) => start + index);

function getPageItems(page: number, totalPages: number): PageItem[] {
  if (totalPages <= 7) return range(1, totalPages);
  if (page <= 4) return [...range(1, 5), "end-ellipsis", totalPages];
  if (page >= totalPages - 3)
    return [1, "start-ellipsis", ...range(totalPages - 4, totalPages)];
  return [
    1,
    "start-ellipsis",
    ...range(page - 1, page + 1),
    "end-ellipsis",
    totalPages,
  ];
}

interface PaginationProps {
  page: number;
  totalPages: number;
  onPageChange: (page: number) => void;
  label: string;
  className?: string;
}

export function Pagination({
  page,
  totalPages,
  onPageChange,
  label,
  className,
}: PaginationProps) {
  const itemClassName = "size-8 p-0 text-sm sm:size-9";

  return (
    <nav aria-label={label} className={className}>
      <ul className="flex flex-wrap items-center justify-center gap-0.5 sm:gap-1">
        <li>
          <Button
            type="button"
            size="icon"
            variant="ghost"
            aria-label="이전 페이지"
            className={itemClassName}
            disabled={page <= 1}
            onClick={() => onPageChange(page - 1)}
          >
            <ChevronLeft className="size-4" />
          </Button>
        </li>
        {getPageItems(page, totalPages).map((item) => (
          <li key={item}>
            {typeof item === "number" ? (
              <Button
                type="button"
                size="icon"
                variant={item === page ? "primary" : "ghost"}
                aria-label={`${item}페이지`}
                aria-current={item === page ? "page" : undefined}
                className={itemClassName}
                onClick={() => onPageChange(item)}
              >
                {item}
              </Button>
            ) : (
              <span
                aria-hidden
                className={cn(
                  itemClassName,
                  "flex items-center justify-center text-muted-foreground",
                )}
              >
                …
              </span>
            )}
          </li>
        ))}
        <li>
          <Button
            type="button"
            size="icon"
            variant="ghost"
            aria-label="다음 페이지"
            className={itemClassName}
            disabled={page >= totalPages}
            onClick={() => onPageChange(page + 1)}
          >
            <ChevronRight className="size-4" />
          </Button>
        </li>
      </ul>
    </nav>
  );
}
