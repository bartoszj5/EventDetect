
export interface ObjectCategory {
  value: string;
  label: string;
  icon: string;
}

export const objectCategories: ObjectCategory[] = [
  {
    value: "people",
    label: "People",
    icon: "👤"
  },
  {
    value: "vehicles",
    label: "Vehicles",
    icon: "🚗"
  },
  {
    value: "animals",
    label: "Animals",
    icon: "🐾"
  },
  {
    value: "other",
    label: "Other objects",
    icon: "📦"
  }
];

export const getCategoryDisplayName = (category: string): string => {
  const cat = objectCategories.find(c => c.value === category);
  return cat ? cat.label : category;
};

const classToCategoryMap: Record<string, string> = {
  "person": "people",

  "car": "vehicles",
  "motorcycle": "vehicles",
  "bus": "vehicles",
  "truck": "vehicles",
  "bicycle": "vehicles",
  "train": "vehicles",
  "boat": "vehicles",

  "dog": "animals",
  "cat": "animals",
  "bird": "animals",
  "horse": "animals",
  "sheep": "animals",
  "cow": "animals",
  "elephant": "animals",
  "bear": "animals",
  "zebra": "animals",
  "giraffe": "animals",
};

const getCategoryForClass = (className: string): string => {
  return classToCategoryMap[className.toLowerCase()] || "other";
};

export const getClassesForCategory = (category: string): string[] => {
  return Object.entries(classToCategoryMap)
    .filter(([, cat]) => cat === category.toLowerCase())
    .map(([className]) => className);
};

export { getCategoryForClass };