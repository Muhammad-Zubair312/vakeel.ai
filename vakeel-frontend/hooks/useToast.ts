import { toast } from "sonner";

export interface ToastOptions {
  description?: string;
}

// Thin typed wrapper around sonner so call sites reach for one consistent,
// typed surface instead of importing `toast` from "sonner" ad hoc.
export function useToast() {
  return {
    success: (message: string, options?: ToastOptions) => toast.success(message, options),
    error: (message: string, options?: ToastOptions) => toast.error(message, options),
    warning: (message: string, options?: ToastOptions) => toast.warning(message, options),
    info: (message: string, options?: ToastOptions) => toast.info(message, options),
  };
}
