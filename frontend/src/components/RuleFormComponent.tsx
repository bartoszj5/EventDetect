
import React, { useEffect } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import type { Rule, RuleCreate, RuleUpdate } from "../services/api";
import { rulesAPI } from "../services/api";
import { objectCategories } from "../data/objectCategories";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  CardFooter,
} from "./ui/Card";
import { Button } from "./ui/Button";
import { Input } from "./ui/Input";
import { X, AlertCircle } from "lucide-react";
import { cn } from "../lib/utils";

const ruleSchema = z.object({
  name: z.string().min(1, "Rule name is required").max(100, "Name cannot exceed 100 characters"),
  object_category: z.enum(["people", "vehicles", "animals", "other"]),
  camera_id: z.string().min(1, "Camera ID is required").max(50, "Camera ID cannot exceed 50 characters"),
  time_start: z.string().regex(/^([0-1]?[0-9]|2[0-3]):[0-5][0-9]$/, "Provide valid time in HH:MM format"),
  time_end: z.string().regex(/^([0-1]?[0-9]|2[0-3]):[0-5][0-9]$/, "Provide valid time in HH:MM format"),
  min_confidence: z.number().min(0, "Confidence threshold must be >= 0").max(1, "Confidence threshold must be <= 1"),
  min_objects: z.number().int("Object count must be an integer").min(1, "Minimum object count is 1").max(100, "Maximum object count is 100"),
  is_active: z.boolean(),
}).refine((data) => {
  const startTime = data.time_start;
  const endTime = data.time_end;
  return startTime < endTime;
}, {
  message: "Start time must be earlier than end time",
  path: ["time_end"],
});

type RuleFormData = z.infer<typeof ruleSchema>;

interface RuleFormComponentProps {
  rule?: Rule | null;
  onSave: () => void;
  onCancel: () => void;
}

const RuleFormComponent: React.FC<RuleFormComponentProps> = ({
  rule,
  onSave,
  onCancel,
}) => {
  const isEditing = !!rule;

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
    reset,
  } = useForm<RuleFormData>({
    resolver: zodResolver(ruleSchema),
    defaultValues: {
      name: "",
      object_category: "people",
      camera_id: "",
      time_start: "00:00",
      time_end: "23:59",
      min_confidence: 0.5,
      min_objects: 1,
      is_active: true,
    },
  });

  useEffect(() => {
    if (rule) {
      reset({
        name: rule.name,
        object_category: rule.object_category as "people" | "vehicles" | "animals" | "other",
        camera_id: rule.camera_id,
        time_start: rule.time_start.slice(0, 5),
        time_end: rule.time_end.slice(0, 5),
        min_confidence: rule.min_confidence,
        min_objects: rule.min_objects,
        is_active: rule.is_active,
      });
    }
  }, [rule, reset]);

  const onSubmit = async (data: RuleFormData) => {
    const ruleData = {
      ...data,
      time_start: data.time_start + ":00",
      time_end: data.time_end + ":00",
    };

    if (isEditing && rule) {
      await rulesAPI.update(rule.id, ruleData as RuleUpdate);
    } else {
      await rulesAPI.create(ruleData as RuleCreate);
    }

    onSave();
  };

  const objectCategoryOptions = objectCategories;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-sm p-4 animate-in fade-in duration-200">
      <Card className="w-full max-w-lg shadow-2xl animate-in zoom-in-95 duration-200 max-h-[90vh] flex flex-col">
        <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-4 border-b border-gray-100 dark:border-gray-800">
          <CardTitle className="text-xl font-semibold">
            {isEditing ? "Edit rule" : "Create new rule"}
          </CardTitle>
          <Button
            variant="ghost"
            size="icon"
            onClick={onCancel}
            className="h-8 w-8 rounded-full"
          >
            <X className="h-4 w-4" />
            <span className="sr-only">Close</span>
          </Button>
        </CardHeader>

        <div className="overflow-y-auto flex-1">
          <form onSubmit={handleSubmit(onSubmit)} id="rule-form">
            <CardContent className="space-y-4 pt-6">
              {(errors.root || errors.time_end) && (
                <div className="bg-destructive/15 text-destructive text-sm p-3 rounded-md flex items-center gap-2">
                  <AlertCircle className="h-4 w-4" />
                  <span>{errors.root?.message || errors.time_end?.message}</span>
                </div>
              )}

              <div className="space-y-2">
                <label
                  htmlFor="name"
                  className="text-sm font-medium leading-none peer-disabled:cursor-not-allowed peer-disabled:opacity-70"
                >
                  Rule name <span className="text-destructive">*</span>
                </label>
                <Input
                  type="text"
                  id="name"
                  {...register("name")}
                  placeholder="e.g. Person detection at entrance"
                />
                {errors.name && (
                  <p className="text-sm text-destructive">{errors.name.message}</p>
                )}
              </div>

              <div className="space-y-2">
                <label
                  htmlFor="object_category"
                  className="text-sm font-medium leading-none peer-disabled:cursor-not-allowed peer-disabled:opacity-70"
                >
                  Object category <span className="text-destructive">*</span>
                </label>
                <select
                  id="object_category"
                  {...register("object_category")}
                  className={cn(
                    "flex h-9 w-full rounded-md border border-gray-200 bg-transparent px-3 py-1 text-sm shadow-sm transition-colors",
                    "focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-gray-950",
                    "disabled:cursor-not-allowed disabled:opacity-50",
                    "dark:border-gray-800 dark:bg-gray-950 dark:focus-visible:ring-gray-300"
                  )}
                >
                  {objectCategoryOptions.map((option) => (
                    <option key={option.value} value={option.value}>
                      {option.label}
                    </option>
                  ))}
                </select>
                {errors.object_category && (
                  <p className="text-sm text-destructive">{errors.object_category.message}</p>
                )}
              </div>

              <div className="space-y-2">
                <label
                  htmlFor="camera_id"
                  className="text-sm font-medium leading-none peer-disabled:cursor-not-allowed peer-disabled:opacity-70"
                >
                  Camera ID <span className="text-destructive">*</span>
                </label>
                <Input
                  type="text"
                  id="camera_id"
                  {...register("camera_id")}
                  placeholder="e.g. front-door, parking"
                />
                {errors.camera_id && (
                  <p className="text-sm text-destructive">{errors.camera_id.message}</p>
                )}
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div className="space-y-2">
                  <label
                    htmlFor="time_start"
                    className="text-sm font-medium leading-none peer-disabled:cursor-not-allowed peer-disabled:opacity-70"
                  >
                    Start time
                  </label>
                  <Input
                    type="time"
                    id="time_start"
                    {...register("time_start")}
                  />
                  {errors.time_start && (
                    <p className="text-sm text-destructive">{errors.time_start.message}</p>
                  )}
                </div>
                <div className="space-y-2">
                  <label
                    htmlFor="time_end"
                    className="text-sm font-medium leading-none peer-disabled:cursor-not-allowed peer-disabled:opacity-70"
                  >
                    End time
                  </label>
                  <Input
                    type="time"
                    id="time_end"
                    {...register("time_end")}
                  />
                  {errors.time_end && !errors.root && (
                    <p className="text-sm text-destructive">{errors.time_end.message}</p>
                  )}
                </div>
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div className="space-y-2">
                  <label
                    htmlFor="min_confidence"
                    className="text-sm font-medium leading-none peer-disabled:cursor-not-allowed peer-disabled:opacity-70"
                  >
                    Confidence threshold
                  </label>
                  <Input
                    type="number"
                    id="min_confidence"
                    {...register("min_confidence", { valueAsNumber: true })}
                    min="0"
                    max="1"
                    step="0.1"
                  />
                  {errors.min_confidence && (
                    <p className="text-sm text-destructive">{errors.min_confidence.message}</p>
                  )}
                  <p className="text-[10px] text-muted-foreground">
                    Value 0.0 - 1.0
                  </p>
                </div>
                <div className="space-y-2">
                  <label
                    htmlFor="min_objects"
                    className="text-sm font-medium leading-none peer-disabled:cursor-not-allowed peer-disabled:opacity-70"
                  >
                    Min. object count
                  </label>
                  <Input
                    type="number"
                    id="min_objects"
                    {...register("min_objects", { valueAsNumber: true })}
                    min="1"
                  />
                  {errors.min_objects && (
                    <p className="text-sm text-destructive">{errors.min_objects.message}</p>
                  )}
                </div>
              </div>

              <div className="flex items-center space-x-2 pt-2">
                <input
                  type="checkbox"
                  id="is_active"
                  {...register("is_active")}
                  className="h-4 w-4 rounded border-gray-300 text-primary focus:ring-primary"
                />
                <label
                  htmlFor="is_active"
                  className="text-sm font-medium leading-none peer-disabled:cursor-not-allowed peer-disabled:opacity-70"
                >
                  Rule active
                </label>
              </div>
            </CardContent>
          </form>
        </div>

        <CardFooter className="flex justify-end space-x-2 border-t border-gray-100 dark:border-gray-800 pt-4">
          <Button variant="outline" type="button" onClick={onCancel}>
            Cancel
          </Button>
          <Button type="submit" form="rule-form" disabled={isSubmitting}>
            {isSubmitting ? (
              <>
                <span className="animate-spin mr-2">⏳</span>
                Saving...
              </>
            ) : isEditing ? (
              "Update"
            ) : (
              "Create rule"
            )}
          </Button>
        </CardFooter>
      </Card>
    </div>
  );
};

export default RuleFormComponent;




