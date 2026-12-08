import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const buttonVariants = cva(
  "inline-flex items-center justify-center gap-2 whitespace-nowrap text-xs font-semibold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-offset-2 disabled:pointer-events-none disabled:opacity-50 cursor-pointer",
  {
    variants: {
      variant: {
        default: "bg-[var(--ea-accent,#10b981)] text-[var(--ea-accent-fg,#052e20)] hover:opacity-90",
        outline:
          "border border-[var(--ea-border,#242934)] bg-transparent text-[var(--ea-text,#ededef)] hover:border-[var(--ea-accent,#10b981)]",
        ghost:
          "bg-transparent text-[var(--ea-muted,#939bb0)] hover:text-[var(--ea-text,#ededef)] hover:bg-white/5",
        subtle:
          "border border-[var(--ea-border,#242934)] bg-[var(--ea-surface-2,#151922)] text-[var(--ea-text,#ededef)] hover:border-[var(--ea-accent,#10b981)]",
      },
      size: {
        sm: "h-7 px-3 rounded-full text-[11px]",
        md: "h-9 px-4 rounded-full text-xs",
        square: "h-8 px-3 rounded-[4px] text-xs",
      },
    },
    defaultVariants: {
      variant: "outline",
      size: "md",
    },
  }
);

export interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof buttonVariants> {}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant, size, ...props }, ref) => (
    <button
      ref={ref}
      className={cn(buttonVariants({ variant, size }), className)}
      {...props}
    />
  )
);
Button.displayName = "Button";
