import React, { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { AlertTriangle, CheckCircle2, Loader2, Lock, Save, User } from "lucide-react";

import { useAuth } from "../contexts/AuthContext";
import { authAPI } from "../services/api";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "../components/ui/Card";
import { Button } from "../components/ui/Button";
import { Input } from "../components/ui/Input";

const usernameSchema = z.object({
  new_username: z.string().trim().min(3, "Username must have at least 3 characters").max(50, "Username cannot exceed 50 characters"),
  current_password: z.string().min(1, "Current password is required").max(100, "Password cannot exceed 100 characters"),
});

const passwordSchema = z.object({
  current_password: z.string().min(1, "Current password is required").max(100, "Password cannot exceed 100 characters"),
  new_password: z.string().min(8, "New password must have at least 8 characters").max(100, "Password cannot exceed 100 characters"),
  confirm_password: z.string().min(8, "Please confirm the new password"),
}).refine((data) => data.new_password === data.confirm_password, {
  message: "Passwords do not match",
  path: ["confirm_password"],
});

type UsernameFormData = z.infer<typeof usernameSchema>;
type PasswordFormData = z.infer<typeof passwordSchema>;

const AccountPage: React.FC = () => {
  const { username, updateSession } = useAuth();
  const [usernameError, setUsernameError] = useState<string | null>(null);
  const [usernameSuccess, setUsernameSuccess] = useState<string | null>(null);
  const [passwordError, setPasswordError] = useState<string | null>(null);
  const [passwordSuccess, setPasswordSuccess] = useState<string | null>(null);

  const {
    register: registerUsername,
    handleSubmit: handleUsernameSubmit,
    formState: { errors: usernameFormErrors, isSubmitting: isUsernameSubmitting },
    reset: resetUsernameForm,
  } = useForm<UsernameFormData>({
    resolver: zodResolver(usernameSchema),
    defaultValues: {
      new_username: username ?? "",
      current_password: "",
    },
  });

  const {
    register: registerPassword,
    handleSubmit: handlePasswordSubmit,
    formState: { errors: passwordFormErrors, isSubmitting: isPasswordSubmitting },
    reset: resetPasswordForm,
  } = useForm<PasswordFormData>({
    resolver: zodResolver(passwordSchema),
    defaultValues: {
      current_password: "",
      new_password: "",
      confirm_password: "",
    },
  });

  const onSubmitUsername = async (data: UsernameFormData) => {
    setUsernameError(null);
    setUsernameSuccess(null);

    const nextUsername = data.new_username.trim();
    if (nextUsername === username) {
      setUsernameError("New username must be different from current username.");
      return;
    }

    try {
      const response = await authAPI.changeUsername(nextUsername, data.current_password);
      updateSession(response.username, response.access_token);
      setUsernameSuccess("Username updated successfully.");
      resetUsernameForm({ new_username: response.username, current_password: "" });
    } catch (error) {
      setUsernameError(error instanceof Error ? error.message : "Failed to update username.");
    }
  };

  const onSubmitPassword = async (data: PasswordFormData) => {
    setPasswordError(null);
    setPasswordSuccess(null);

    try {
      await authAPI.changePassword(data.current_password, data.new_password);
      setPasswordSuccess("Password updated successfully.");
      resetPasswordForm();
    } catch (error) {
      setPasswordError(error instanceof Error ? error.message : "Failed to update password.");
    }
  };

  return (
    <div className="space-y-6">
      <div className="rounded-2xl border border-gray-200 dark:border-gray-800 bg-gradient-to-r from-slate-100 to-blue-50 dark:from-gray-900 dark:to-slate-900 p-6">
        <h1 className="text-3xl font-bold tracking-tight text-gray-900 dark:text-white">
          Account settings
        </h1>
        <p className="mt-2 text-gray-600 dark:text-gray-300">
          Manage your username and password for the admin panel.
        </p>
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <User className="h-5 w-5" />
              Change username
            </CardTitle>
            <CardDescription>
              Current username: <span className="font-semibold">{username}</span>
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleUsernameSubmit(onSubmitUsername)} className="space-y-4">
              <div className="space-y-2">
                <label htmlFor="new-username" className="text-sm font-medium text-gray-700 dark:text-gray-300">
                  New username
                </label>
                <Input
                  id="new-username"
                  type="text"
                  autoComplete="username"
                  placeholder="Enter new username"
                  {...registerUsername("new_username")}
                />
                {usernameFormErrors.new_username && (
                  <p className="text-sm text-destructive">{usernameFormErrors.new_username.message}</p>
                )}
              </div>

              <div className="space-y-2">
                <label htmlFor="username-current-password" className="text-sm font-medium text-gray-700 dark:text-gray-300">
                  Current password
                </label>
                <Input
                  id="username-current-password"
                  type="password"
                  autoComplete="current-password"
                  placeholder="Confirm with current password"
                  {...registerUsername("current_password")}
                />
                {usernameFormErrors.current_password && (
                  <p className="text-sm text-destructive">{usernameFormErrors.current_password.message}</p>
                )}
              </div>

              {usernameError && (
                <div className="rounded-md border border-red-200 bg-red-50 dark:bg-red-900/20 dark:border-red-800 px-3 py-2 text-sm text-red-700 dark:text-red-300 flex items-center gap-2">
                  <AlertTriangle className="h-4 w-4 flex-shrink-0" />
                  <span>{usernameError}</span>
                </div>
              )}

              {usernameSuccess && (
                <div className="rounded-md border border-green-200 bg-green-50 dark:bg-green-900/20 dark:border-green-800 px-3 py-2 text-sm text-green-700 dark:text-green-300 flex items-center gap-2">
                  <CheckCircle2 className="h-4 w-4 flex-shrink-0" />
                  <span>{usernameSuccess}</span>
                </div>
              )}

              <Button type="submit" disabled={isUsernameSubmitting} className="w-full gap-2">
                {isUsernameSubmitting ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    Saving...
                  </>
                ) : (
                  <>
                    <Save className="h-4 w-4" />
                    Save username
                  </>
                )}
              </Button>
            </form>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Lock className="h-5 w-5" />
              Change password
            </CardTitle>
            <CardDescription>
              Use a strong password with at least 8 characters.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handlePasswordSubmit(onSubmitPassword)} className="space-y-4">
              <div className="space-y-2">
                <label htmlFor="current-password" className="text-sm font-medium text-gray-700 dark:text-gray-300">
                  Current password
                </label>
                <Input
                  id="current-password"
                  type="password"
                  autoComplete="current-password"
                  placeholder="Enter current password"
                  {...registerPassword("current_password")}
                />
                {passwordFormErrors.current_password && (
                  <p className="text-sm text-destructive">{passwordFormErrors.current_password.message}</p>
                )}
              </div>

              <div className="space-y-2">
                <label htmlFor="new-password" className="text-sm font-medium text-gray-700 dark:text-gray-300">
                  New password
                </label>
                <Input
                  id="new-password"
                  type="password"
                  autoComplete="new-password"
                  placeholder="Enter new password"
                  {...registerPassword("new_password")}
                />
                {passwordFormErrors.new_password && (
                  <p className="text-sm text-destructive">{passwordFormErrors.new_password.message}</p>
                )}
              </div>

              <div className="space-y-2">
                <label htmlFor="confirm-password" className="text-sm font-medium text-gray-700 dark:text-gray-300">
                  Confirm new password
                </label>
                <Input
                  id="confirm-password"
                  type="password"
                  autoComplete="new-password"
                  placeholder="Repeat new password"
                  {...registerPassword("confirm_password")}
                />
                {passwordFormErrors.confirm_password && (
                  <p className="text-sm text-destructive">{passwordFormErrors.confirm_password.message}</p>
                )}
              </div>

              {passwordError && (
                <div className="rounded-md border border-red-200 bg-red-50 dark:bg-red-900/20 dark:border-red-800 px-3 py-2 text-sm text-red-700 dark:text-red-300 flex items-center gap-2">
                  <AlertTriangle className="h-4 w-4 flex-shrink-0" />
                  <span>{passwordError}</span>
                </div>
              )}

              {passwordSuccess && (
                <div className="rounded-md border border-green-200 bg-green-50 dark:bg-green-900/20 dark:border-green-800 px-3 py-2 text-sm text-green-700 dark:text-green-300 flex items-center gap-2">
                  <CheckCircle2 className="h-4 w-4 flex-shrink-0" />
                  <span>{passwordSuccess}</span>
                </div>
              )}

              <Button type="submit" disabled={isPasswordSubmitting} className="w-full gap-2">
                {isPasswordSubmitting ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    Saving...
                  </>
                ) : (
                  <>
                    <Save className="h-4 w-4" />
                    Save password
                  </>
                )}
              </Button>
            </form>
          </CardContent>
        </Card>
      </div>
    </div>
  );
};

export default AccountPage;
