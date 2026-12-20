export function UserBubble({ text }: { text: string }) {
  return (
    <div className="ml-auto w-fit max-w-[85%] rounded-[14px_14px_4px_14px] bg-brand px-4 py-2.5 wrap-anywhere whitespace-pre-wrap text-on-brand">
      {text}
    </div>
  );
}
