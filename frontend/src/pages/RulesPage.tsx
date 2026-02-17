
import React, { useState } from "react";
import RulesTableComponent from "../components/RulesTableComponent";
import RuleFormComponent from "../components/RuleFormComponent";
import type { Rule } from "../services/api";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "../components/ui/Card";
import { Button } from "../components/ui/Button";
import { Plus, Settings2 } from "lucide-react";

const RulesPage: React.FC = () => {
  const [showForm, setShowForm] = useState(false);
  const [editingRule, setEditingRule] = useState<Rule | null>(null);
  const [refreshTrigger, setRefreshTrigger] = useState(0);

  const handleCreateRule = () => {
    setEditingRule(null);
    setShowForm(true);
  };

  const handleEditRule = (rule: Rule) => {
    setEditingRule(rule);
    setShowForm(true);
  };

  const handleFormSave = () => {
    setShowForm(false);
    setEditingRule(null);
    setRefreshTrigger((prev) => prev + 1);
  };

  const handleFormCancel = () => {
    setShowForm(false);
    setEditingRule(null);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight text-gray-900 dark:text-white">
            Rule management
          </h1>
          <p className="text-gray-500 dark:text-gray-400">
            Configure object detection rules for different cameras and time ranges
          </p>
        </div>
        <Button onClick={handleCreateRule} className="gap-2">
          <Plus className="h-4 w-4" />
          New rule
        </Button>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Settings2 className="h-5 w-5" />
            Rule list
          </CardTitle>
          <CardDescription>
            Manage active detection rules in the system
          </CardDescription>
        </CardHeader>
        <CardContent>
          <RulesTableComponent
            onEditRule={handleEditRule}
            onCreateRule={handleCreateRule}
            refreshTrigger={refreshTrigger}
          />
        </CardContent>
      </Card>

      {showForm && (
        <RuleFormComponent
          rule={editingRule}
          onSave={handleFormSave}
          onCancel={handleFormCancel}
        />
      )}
    </div>
  );
};

export default RulesPage;




