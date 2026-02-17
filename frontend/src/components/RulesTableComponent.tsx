
import React, { useState, useEffect } from "react";
import type { Rule } from "../services/api";
import { rulesAPI } from "../services/api";
import websocketService from "../services/websocket";
import type { RuleUpdate } from "../services/websocket";
import { getCategoryDisplayName } from "../data/objectCategories";
import { Card, CardContent } from "./ui/Card";
import { Button } from "./ui/Button";
import { Badge } from "./ui/Badge";
import {
  Pencil,
  Trash2,
  Power,
  PowerOff,
  Loader2,
  Clock,
  Camera as CameraIcon,
  CheckCircle2,
  AlertTriangle,
} from "lucide-react";

interface RulesTableComponentProps {
  onEditRule: (rule: Rule) => void;
  onCreateRule: () => void;
  refreshTrigger?: number;
}

const RulesTableComponent: React.FC<RulesTableComponentProps> = ({
  onEditRule,
  onCreateRule,
  refreshTrigger,
}) => {
  const [rules, setRules] = useState<Rule[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<number | null>(null);

  const fetchRules = async () => {
    try {
      setError(null);
      const data = await rulesAPI.getAll();
      setRules(data);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Error while fetching rules"
      );
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchRules();

    const unsubscribeRuleUpdate = websocketService.onRuleUpdate(
      (ruleUpdate: RuleUpdate) => {
        setRules((prevRules) => {
          if (ruleUpdate.action === "create") {
            const newRule: Rule = {
              id: ruleUpdate.rule.id,
              name: ruleUpdate.rule.name,
              object_category: ruleUpdate.rule.object_category,
              camera_id: ruleUpdate.rule.camera_id,
              time_start: ruleUpdate.rule.time_start || "00:00",
              time_end: ruleUpdate.rule.time_end || "23:59",
              min_confidence: ruleUpdate.rule.min_confidence || 0.5,
              min_objects: ruleUpdate.rule.min_objects || 1,
              is_active: ruleUpdate.rule.is_active,
              created_at:
                ruleUpdate.rule.created_at || new Date().toISOString(),
              updated_at: ruleUpdate.rule.updated_at,
            };
            const exists = prevRules.some((rule) => rule.id === newRule.id);
            if (exists) return prevRules;
            return [...prevRules, newRule];
          } else if (ruleUpdate.action === "update") {
            return prevRules.map((rule) =>
              rule.id === ruleUpdate.rule.id
                ? {
                    ...rule,
                    name: ruleUpdate.rule.name,
                    object_category: ruleUpdate.rule.object_category,
                    camera_id: ruleUpdate.rule.camera_id,
                    time_start: ruleUpdate.rule.time_start || rule.time_start,
                    time_end: ruleUpdate.rule.time_end || rule.time_end,
                    min_confidence:
                      ruleUpdate.rule.min_confidence || rule.min_confidence,
                    min_objects:
                      ruleUpdate.rule.min_objects || rule.min_objects,
                    is_active: ruleUpdate.rule.is_active,
                    updated_at: ruleUpdate.rule.updated_at,
                  }
                : rule
            );
          } else if (ruleUpdate.action === "delete") {
            return prevRules.filter((rule) => rule.id !== ruleUpdate.rule.id);
          }

          return prevRules;
        });
      }
    );

    return () => {
      unsubscribeRuleUpdate();
    };
  }, [refreshTrigger]);

  const handleDeleteRule = async (id: number) => {
    if (!confirm("Are you sure you want to delete this rule?")) {
      return;
    }

    setDeletingId(id);
    try {
      await rulesAPI.delete(id);
      setRules(rules.filter((rule) => rule.id !== id));
    } catch (err) {
      alert(
        err instanceof Error ? err.message : "Error while deleting rule"
      );
    } finally {
      setDeletingId(null);
    }
  };

  const toggleRuleStatus = async (rule: Rule) => {
    try {
      const updatedRule = await rulesAPI.update(rule.id, {
        is_active: !rule.is_active,
      });
      setRules(rules.map((r) => (r.id === rule.id ? updatedRule : r)));
    } catch (err) {
      alert(
        err instanceof Error ? err.message : "Error while updating rule"
      );
    }
  };

  const formatTime = (timeString: string) => {
    return timeString.slice(0, 5);
  };

  const getObjectIcon = (objectCategory: string) => {
    switch (objectCategory.toLowerCase()) {
      case "people":
        return "👤";
      case "vehicles":
        return "🚗";
      case "animals":
        return "🐾";
      case "other":
        return "📦";
      default:
        return "📦";
    }
  };

  if (loading) {
    return (
      <div className="flex justify-center items-center py-12">
        <Loader2 className="h-8 w-8 animate-spin text-blue-600 dark:text-blue-400" />
        <span className="ml-3 text-gray-600 dark:text-gray-300">
          Loading rules...
        </span>
      </div>
    );
  }

  if (error) {
    return (
      <div className="bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-700 rounded-lg p-6">
        <div className="flex items-center gap-3 mb-4">
          <AlertTriangle className="h-6 w-6 text-red-600 dark:text-red-400" />
          <div>
            <h3 className="text-red-800 dark:text-red-200 font-medium">
              Error
            </h3>
            <p className="text-red-600 dark:text-red-300 text-sm">{error}</p>
          </div>
        </div>
        <Button
          onClick={fetchRules}
          variant="destructive"
          className="gap-2"
        >
          Try again
        </Button>
      </div>
    );
  }

  if (rules.length === 0) {
    return (
      <div className="text-center py-12 bg-gray-50 dark:bg-gray-900/20 rounded-lg border-2 border-dashed border-gray-200 dark:border-gray-700">
        <span className="text-6xl mb-4 block">📋</span>
        <h3 className="text-lg font-medium text-gray-900 dark:text-white mb-2">
          No rules
        </h3>
        <p className="text-gray-600 dark:text-gray-400 mb-4">
          No detection rules have been created yet.
        </p>
        <Button onClick={onCreateRule} className="gap-2">
          Create first rule
        </Button>
      </div>
    );
  }

  return (
    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
      {rules.map((rule) => (
        <Card
          key={rule.id}
          className="overflow-hidden border-l-4"
          style={{
            borderLeftColor: rule.is_active ? "#10b981" : "#ef4444",
          }}
        >
          <CardContent className="p-6">
            <div className="flex justify-between items-start mb-4">
              <div className="flex-1">
                <h3 className="font-bold text-lg text-gray-900 dark:text-white flex items-center gap-2">
                  {rule.name}
                </h3>
                <p className="text-xs text-gray-500 dark:text-gray-400 font-mono mt-1">
                  ID: {rule.id}
                </p>
              </div>
              <Badge
                variant={rule.is_active ? "success" : "destructive"}
                className="gap-1"
              >
                {rule.is_active ? (
                  <CheckCircle2 className="h-3 w-3" />
                ) : (
                  <PowerOff className="h-3 w-3" />
                )}
                {rule.is_active ? "Active" : "Inactive"}
              </Badge>
            </div>

            <div className="space-y-3 mb-6">
              <div>
                <span className="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">
                  Object
                </span>
                <div className="flex items-center gap-2 mt-1">
                  <span className="text-xl">
                    {getObjectIcon(rule.object_category)}
                  </span>
                  <span className="text-sm text-gray-700 dark:text-gray-300">
                    {getCategoryDisplayName(rule.object_category)}
                  </span>
                </div>
              </div>

              <div>
                <span className="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">
                  Camera
                </span>
                <p className="text-sm text-gray-700 dark:text-gray-300 truncate bg-gray-50 dark:bg-gray-900 p-1.5 rounded border border-gray-100 dark:border-gray-800 font-mono mt-1">
                  <CameraIcon className="h-3 w-3 inline mr-1" />
                  {rule.camera_id}
                </p>
              </div>

              <div>
                <span className="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">
                  Active time
                </span>
                <p className="text-sm text-gray-700 dark:text-gray-300 mt-1 flex items-center gap-1">
                  <Clock className="h-3 w-3" />
                  {formatTime(rule.time_start)} - {formatTime(rule.time_end)}
                </p>
              </div>

              <div className="grid grid-cols-2 gap-2">
                <div>
                  <span className="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">
                    Confidence
                  </span>
                  <p className="text-sm text-gray-700 dark:text-gray-300 mt-1">
                    {(rule.min_confidence * 100).toFixed(0)}%
                  </p>
                </div>
                <div>
                  <span className="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">
                    Min. objects
                  </span>
                  <p className="text-sm text-gray-700 dark:text-gray-300 mt-1">
                    {rule.min_objects}
                  </p>
                </div>
              </div>
            </div>

            <div className="flex justify-between items-center pt-4 border-t border-gray-100 dark:border-gray-800">
              <div className="flex gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => onEditRule(rule)}
                  title="Edit"
                >
                  <Pencil className="h-4 w-4" />
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => toggleRuleStatus(rule)}
                  title={rule.is_active ? "Disable" : "Enable"}
                  className={
                    rule.is_active
                      ? "text-orange-600 hover:text-orange-700 hover:bg-orange-50 dark:hover:bg-orange-900/20"
                      : "text-green-600 hover:text-green-700 hover:bg-green-50 dark:hover:bg-green-900/20"
                  }
                >
                  {rule.is_active ? (
                    <PowerOff className="h-4 w-4" />
                  ) : (
                    <Power className="h-4 w-4" />
                  )}
                </Button>
              </div>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => handleDeleteRule(rule.id)}
                disabled={deletingId === rule.id}
                className="text-red-600 hover:text-red-700 hover:bg-red-50 dark:hover:bg-red-900/20"
                title="Delete"
              >
                {deletingId === rule.id ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <Trash2 className="h-4 w-4" />
                )}
              </Button>
            </div>
          </CardContent>
        </Card>
      ))}
    </div>
  );
};

export default RulesTableComponent;




