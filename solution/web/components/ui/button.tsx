import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { Slot } from "radix-ui";
import { cn } from "@/lib/utils";

const buttonVariants = cva(
  "inline-flex shrink-0 cursor-pointer items-center justify-center gap-2 rounded-md font-medium whitespace-nowrap transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring disabled:cursor-default disabled:opacity-50",
  {
    variants: {
      variant: {
        default: "bg-primary font-semibold text-primary-foreground hover:enabled:bg-brand-hover",
        outline: "border border-muted-foreground bg-background text-foreground hover:enabled:border-primary hover:enabled:bg-brand-soft",
        ghost: "text-muted-foreground hover:enabled:bg-brand-soft hover:enabled:text-foreground",
        link: "text-primary underline underline-offset-2 hover:enabled:text-brand-hover",
      },
      size: {
        default: "h-11 px-[18px] text-body",
        sm: "h-8 rounded-sm px-3 text-small",
        icon: "size-8 rounded-sm",
        inline: "text-small",
      },
    },
    defaultVariants: { variant: "default", size: "default" },
  },
);

type ButtonProps = React.ComponentProps<"button"> & VariantProps<typeof buttonVariants> & { asChild?: boolean };

function Button({ className, variant, size, asChild = false, ...props }: ButtonProps) {
  const Comp = asChild ? Slot.Root : "button";
  return <Comp data-slot="button" className={cn(buttonVariants({ variant, size }), className)} {...props} />;
}

export { Button, buttonVariants };
