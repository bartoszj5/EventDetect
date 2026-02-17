
import { useState, useEffect } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { notificationsAPI } from "../services/api";
import { AxiosError } from "axios";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "../components/ui/Card";
import { Button } from "../components/ui/Button";
import { Input } from "../components/ui/Input";
import {
  Bell,
  Mail,
  MessageSquare,
  Save,
  AlertTriangle,
  Loader2,
  CheckCircle2
} from "lucide-react";

const notificationsSchema = z.object({
  email: z.string().optional().refine((email) => {
    if (!email || email.trim() === '') return true;
    return z.string().email().safeParse(email).success;
  }, "Provide a valid email address"),
  email_enabled: z.boolean(),
  discord_enabled: z.boolean(),
  discord_webhook_url: z.string().optional().refine((url) => {
    if (!url || url.trim() === '') return true;
    try {
      new URL(url);
      return url.startsWith('https://discord.com/api/webhooks/');
    } catch {
      return false;
    }
  }, "Provide a valid Discord webhook URL (must start with https://discord.com/api/webhooks/)"),
}).refine((data) => {
  if (data.email_enabled) {
    return data.email && data.email.trim() !== '' && z.string().email().safeParse(data.email).success;
  }
  return true;
}, {
  message: "Email is required when email notifications are enabled",
  path: ["email"],
}).refine((data) => {
  if (data.discord_enabled) {
    if (!data.discord_webhook_url || data.discord_webhook_url.trim() === '') return false;
    try {
      new URL(data.discord_webhook_url);
      return data.discord_webhook_url.startsWith('https://discord.com/api/webhooks/');
    } catch {
      return false;
    }
  }
  return true;
}, {
  message: "Discord webhook URL is required when Discord notifications are enabled",
  path: ["discord_webhook_url"],
});

type NotificationsFormData = z.infer<typeof notificationsSchema>;

const NotificationsPage = () => {
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
    setValue,
    watch,
  } = useForm<NotificationsFormData>({
    resolver: zodResolver(notificationsSchema),
    defaultValues: {
      email: "",
      email_enabled: false,
      discord_enabled: false,
      discord_webhook_url: "",
    },
  });

  const emailEnabled = watch("email_enabled");
  const discordEnabled = watch("discord_enabled");

  useEffect(() => {
    const fetchSettings = async () => {
      try {
        const settings = await notificationsAPI.get();
        setValue("email", settings.email || "");
        setValue("email_enabled", settings.email_enabled || false);
        setValue("discord_enabled", settings.discord_enabled || false);
        setValue("discord_webhook_url", settings.discord_webhook_url || "");
      } catch (err) {
        const axiosError = err as AxiosError;
        if (axiosError.response?.status === 404) {
          setValue("email", "");
          setValue("email_enabled", false);
          setValue("discord_enabled", false);
          setValue("discord_webhook_url", "");
        } else {
          setError("Failed to load notification settings.");
        }
      } finally {
        setIsLoading(false);
      }
    };

    fetchSettings();
  }, [setValue]);

  const onSubmit = async (data: NotificationsFormData) => {
    setError(null);
    setSuccessMessage(null);
    try {
      await notificationsAPI.update(data);
      setSuccessMessage("Settings saved successfully.");
      setTimeout(() => setSuccessMessage(null), 3000);
    } catch (err) {
      const axiosError = err as AxiosError;
      console.error("API Error:", axiosError);
      setError("Failed to save settings.");
    }
  };

  if (isLoading) {
    return (
      <div className="flex justify-center items-center py-12">
        <Loader2 className="h-8 w-8 animate-spin text-blue-600 dark:text-blue-400" />
        <span className="ml-3 text-gray-600 dark:text-gray-300">Loading settings...</span>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight text-gray-900 dark:text-white">
            Notification settings
          </h1>
          <p className="text-gray-500 dark:text-gray-400">
            Configure delivery channels for system alerts
          </p>
        </div>
      </div>

      {error && (
        <div className="bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 rounded-lg p-4 flex items-center gap-3">
          <AlertTriangle className="h-5 w-5 text-red-600 dark:text-red-400" />
          <p className="text-red-700 dark:text-red-300 text-sm font-medium">{error}</p>
        </div>
      )}

      {successMessage && (
        <div className="bg-green-50 dark:bg-green-900/20 border border-green-200 dark:border-green-800 rounded-lg p-4 flex items-center gap-3">
          <CheckCircle2 className="h-5 w-5 text-green-600 dark:text-green-400" />
          <p className="text-green-700 dark:text-green-300 text-sm font-medium">{successMessage}</p>
        </div>
      )}

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Bell className="h-5 w-5" />
            Notification channels
          </CardTitle>
          <CardDescription>
            Select and configure notification methods
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit(onSubmit)} className="space-y-8">

            <div className="space-y-4 p-4 bg-gray-50 dark:bg-gray-900/50 rounded-lg border border-gray-100 dark:border-gray-800">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <Mail className="h-5 w-5 text-blue-600 dark:text-blue-400" />
                  <h3 className="font-medium text-gray-900 dark:text-white">Email notifications</h3>
                </div>
                <div className="flex items-center gap-2">
                  <input
                    id="email-enabled"
                    type="checkbox"
                    {...register("email_enabled")}
                    className="h-4 w-4 text-blue-600 focus:ring-blue-500 border-gray-300 dark:border-gray-600 rounded bg-white dark:bg-gray-700"
                  />
                  <label htmlFor="email-enabled" className="text-sm font-medium text-gray-700 dark:text-gray-300 cursor-pointer select-none">
                    Enabled
                  </label>
                </div>
              </div>

              <div className={`space-y-2 transition-opacity duration-200 ${emailEnabled ? 'opacity-100' : 'opacity-50 pointer-events-none'}`}>
                <label htmlFor="email" className="text-sm font-medium text-gray-700 dark:text-gray-300">
                  Recipient email address
                </label>
                <Input
                  type="email"
                  id="email"
                  {...register("email")}
                  placeholder="e.g. admin@example.com"
                  disabled={!emailEnabled}
                />
                {errors.email && (
                  <p className="text-sm text-destructive">{errors.email.message}</p>
                )}
                <p className="text-xs text-gray-500 dark:text-gray-400">
                  Alerts with detected-object snapshots will be sent to this address.
                </p>
              </div>
            </div>

            <div className="space-y-4 p-4 bg-gray-50 dark:bg-gray-900/50 rounded-lg border border-gray-100 dark:border-gray-800">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <MessageSquare className="h-5 w-5 text-indigo-600 dark:text-indigo-400" />
                  <h3 className="font-medium text-gray-900 dark:text-white">Discord notifications</h3>
                </div>
                <div className="flex items-center gap-2">
                  <input
                    id="discord-enabled"
                    type="checkbox"
                    {...register("discord_enabled")}
                    className="h-4 w-4 text-blue-600 focus:ring-blue-500 border-gray-300 dark:border-gray-600 rounded bg-white dark:bg-gray-700"
                  />
                  <label htmlFor="discord-enabled" className="text-sm font-medium text-gray-700 dark:text-gray-300 cursor-pointer select-none">
                    Enabled
                  </label>
                </div>
              </div>

              <div className={`space-y-2 transition-opacity duration-200 ${discordEnabled ? 'opacity-100' : 'opacity-50 pointer-events-none'}`}>
                <label htmlFor="discord-webhook-url" className="text-sm font-medium text-gray-700 dark:text-gray-300">
                  Discord Webhook URL
                </label>
                <Input
                  type="url"
                  id="discord-webhook-url"
                  {...register("discord_webhook_url")}
                  placeholder="https://discord.com/api/webhooks/..."
                  disabled={!discordEnabled}
                />
                {errors.discord_webhook_url && (
                  <p className="text-sm text-destructive">{errors.discord_webhook_url.message}</p>
                )}
                <p className="text-xs text-gray-500 dark:text-gray-400">
                  Webhook URL from your Discord channel settings.
                </p>
              </div>
            </div>

            <div className="flex justify-end pt-4">
              <Button type="submit" disabled={isSubmitting} className="gap-2 w-full sm:w-auto">
                {isSubmitting ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    Saving...
                  </>
                ) : (
                  <>
                    <Save className="h-4 w-4" />
                    Save settings
                  </>
                )}
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>
    </div>
  );
};

export default NotificationsPage;




