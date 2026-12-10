export type ApplicantFieldName =
  | "AMT_CREDIT"
  | "AMT_GOODS_PRICE"
  | "AMT_INCOME_TOTAL"
  | "DAYS_EMPLOYED"
  | "NAME_EDUCATION_TYPE"
  | "OCCUPATION_TYPE"
  | "ORGANIZATION_TYPE"
  | "NAME_HOUSING_TYPE"
  | "EXT_SOURCE_1"
  | "DAYS_BIRTH"
  | "CODE_GENDER"
  | "FLAG_OWN_CAR"
  | "NAME_FAMILY_STATUS"
  | "DAYS_ID_PUBLISH";

type BaseField = {
  name: ApplicantFieldName;
  label: string;
  hint: string;
  required?: boolean;
};

export type NumberField = BaseField & {
  type: "number";
  min?: number;
  max?: number;
  step?: number;
};

export type SelectField = BaseField & {
  type: "select";
  options: readonly { label: string; value: string }[];
};

export type ApplicantField = NumberField | SelectField;

export type ApplicantFormValues = Record<ApplicantFieldName, string>;
export type ApplicantFormErrors = Partial<
  Record<ApplicantFieldName, string>
>;
export type ApplicantPayload = Record<
  ApplicantFieldName,
  number | string | null
>;

const educationOptions = [
  { label: "Academic degree", value: "Academic degree" },
  { label: "Higher education", value: "Higher education" },
  { label: "Incomplete higher", value: "Incomplete higher" },
  { label: "Lower secondary", value: "Lower secondary" },
  { label: "Secondary / secondary special", value: "Secondary / secondary special" },
] as const;

const occupationOptions = [
  "Accountants",
  "Cleaning staff",
  "Cooking staff",
  "Core staff",
  "Drivers",
  "HR staff",
  "High skill tech staff",
  "IT staff",
  "Laborers",
  "Low-skill Laborers",
  "Managers",
  "Medicine staff",
  "Private service staff",
  "Realty agents",
  "Sales staff",
  "Secretaries",
  "Security staff",
  "Waiters/barmen staff",
] as const;

const organizationOptions = [
  "Advertising",
  "Agriculture",
  "Bank",
  "Business Entity Type 1",
  "Business Entity Type 2",
  "Business Entity Type 3",
  "Cleaning",
  "Construction",
  "Culture",
  "Electricity",
  "Emergency",
  "Government",
  "Hotel",
  "Housing",
  "Industry: type 1",
  "Industry: type 10",
  "Industry: type 11",
  "Industry: type 12",
  "Industry: type 13",
  "Industry: type 2",
  "Industry: type 3",
  "Industry: type 4",
  "Industry: type 5",
  "Industry: type 6",
  "Industry: type 7",
  "Industry: type 8",
  "Industry: type 9",
  "Insurance",
  "Kindergarten",
  "Legal Services",
  "Medicine",
  "Military",
  "Mobile",
  "Other",
  "Police",
  "Postal",
  "Realtor",
  "Religion",
  "Restaurant",
  "School",
  "Security",
  "Security Ministries",
  "Self-employed",
  "Services",
  "Telecom",
  "Trade: type 1",
  "Trade: type 2",
  "Trade: type 3",
  "Trade: type 4",
  "Trade: type 5",
  "Trade: type 6",
  "Trade: type 7",
  "Transport: type 1",
  "Transport: type 2",
  "Transport: type 3",
  "Transport: type 4",
  "University",
  "XNA",
] as const;

function optionsFrom(values: readonly string[]) {
  return values.map((value) => ({ label: value, value }));
}

export const applicantFieldGroups: {
  title: string;
  description: string;
  fields: readonly ApplicantField[];
}[] = [
  {
    title: "Loan",
    description: "Enter the applicant's requested loan and employment details.",
    fields: [
      {
        name: "AMT_CREDIT",
        label: "Loan amount",
        type: "number",
        required: true,
        min: 0,
        max: 4_050_000,
        step: 0.01,
        hint: "Greater than 0; maximum 4,050,000 from the training data.",
      },
      {
        name: "AMT_GOODS_PRICE",
        label: "Goods price",
        type: "number",
        required: true,
        min: 0,
        step: 0.01,
        hint: "Enter a positive amount.",
      },
      {
        name: "AMT_INCOME_TOTAL",
        label: "Annual income",
        type: "number",
        required: true,
        min: 0,
        step: 0.01,
        hint: "Enter a positive amount.",
      },
      {
        name: "DAYS_EMPLOYED",
        label: "Years employed",
        type: "number",
        min: 0,
        max: 60,
        step: 0.1,
        hint: "Optional, 0 to 60 years; converted to the model's day-count format.",
      },
      {
        name: "NAME_EDUCATION_TYPE",
        label: "Education",
        type: "select",
        required: true,
        options: educationOptions,
        hint: "Choose a category observed in the training data.",
      },
      {
        name: "OCCUPATION_TYPE",
        label: "Occupation type",
        type: "select",
        options: optionsFrom(occupationOptions),
        hint: "Optional; leave blank if not provided.",
      },
      {
        name: "ORGANIZATION_TYPE",
        label: "Organization type",
        type: "select",
        options: optionsFrom(organizationOptions),
        hint: "Optional; leave blank if not provided.",
      },
      {
        name: "NAME_HOUSING_TYPE",
        label: "Housing type",
        type: "select",
        options: optionsFrom([
          "Co-op apartment",
          "House / apartment",
          "Municipal apartment",
          "Office apartment",
          "Rented apartment",
          "With parents",
        ]),
        hint: "Optional; leave blank if not provided.",
      },
    ],
  },
  {
    title: "Applicant",
    description: "Sensitive attributes are optional and used only as model inputs.",
    fields: [
      {
        name: "DAYS_BIRTH",
        label: "Age (years)",
        type: "number",
        min: 18,
        max: 100,
        step: 0.1,
        hint: "Optional, 18 to 100 years; sensitive attribute.",
      },
      {
        name: "CODE_GENDER",
        label: "Gender",
        type: "select",
        options: [
          { label: "Female (F)", value: "F" },
          { label: "Male (M)", value: "M" },
          { label: "Not recorded (XNA)", value: "XNA" },
        ],
        hint: "Optional; sensitive attribute.",
      },
      {
        name: "FLAG_OWN_CAR",
        label: "Owns a car",
        type: "select",
        required: true,
        options: [
          { label: "Yes", value: "Y" },
          { label: "No", value: "N" },
        ],
        hint: "Select Yes or No.",
      },
      {
        name: "NAME_FAMILY_STATUS",
        label: "Family status",
        type: "select",
        options: optionsFrom([
          "Civil marriage",
          "Married",
          "Separated",
          "Single / not married",
          "Unknown",
          "Widow",
        ]),
        hint: "Optional; leave blank if not provided.",
      },
    ],
  },
  {
    title: "Credit history",
    description: "External score values are optional and must be between 0 and 1.",
    fields: [
      {
        name: "EXT_SOURCE_1",
        label: "External score 1",
        type: "number",
        min: 0,
        max: 1,
        step: 0.01,
        hint: "Optional score from 0 to 1.",
      },
      {
        name: "DAYS_ID_PUBLISH",
        label: "Years since ID issue",
        type: "number",
        min: 0,
        max: 20,
        step: 0.1,
        hint: "Optional, 0 to 20 years; converted to the model's day-count format.",
      },
    ],
  },
];

export const emptyApplicantForm: ApplicantFormValues = {
  AMT_CREDIT: "",
  AMT_GOODS_PRICE: "",
  AMT_INCOME_TOTAL: "",
  DAYS_EMPLOYED: "",
  NAME_EDUCATION_TYPE: "",
  OCCUPATION_TYPE: "",
  ORGANIZATION_TYPE: "",
  NAME_HOUSING_TYPE: "",
  EXT_SOURCE_1: "",
  DAYS_BIRTH: "",
  CODE_GENDER: "",
  FLAG_OWN_CAR: "",
  NAME_FAMILY_STATUS: "",
  DAYS_ID_PUBLISH: "",
};

export const sampleApplicantForm: ApplicantFormValues = {
  AMT_CREDIT: "500000",
  AMT_GOODS_PRICE: "450000",
  AMT_INCOME_TOTAL: "250000",
  DAYS_EMPLOYED: "4",
  NAME_EDUCATION_TYPE: "Higher education",
  OCCUPATION_TYPE: "Core staff",
  ORGANIZATION_TYPE: "Business Entity Type 3",
  NAME_HOUSING_TYPE: "House / apartment",
  EXT_SOURCE_1: "0.62",
  DAYS_BIRTH: "34",
  CODE_GENDER: "F",
  FLAG_OWN_CAR: "Y",
  NAME_FAMILY_STATUS: "Married",
  DAYS_ID_PUBLISH: "3",
};

const fieldsByName = new Map(
  applicantFieldGroups.flatMap((group) =>
    group.fields.map((field) => [field.name, field] as const),
  ),
);

export function validateApplicantField(
  name: ApplicantFieldName,
  value: string,
): string | undefined {
  const field = fieldsByName.get(name);
  if (!field) {
    throw new Error(`Unknown applicant field: ${name}`);
  }

  const trimmedValue = value.trim();
  if (!trimmedValue) {
    return field.required ? "This field is required." : undefined;
  }

  if (field.type === "select") {
    if (!field.options.some((option) => option.value === trimmedValue)) {
      return "Choose one of the listed options.";
    }
    return undefined;
  }

  const numericValue = Number(trimmedValue);
  if (!Number.isFinite(numericValue)) {
    return "Enter a valid number.";
  }
  if (field.name === "AMT_CREDIT" && numericValue <= 0) {
    return "Enter an amount greater than 0.";
  }
  if (
    field.name !== "AMT_CREDIT" &&
    field.name !== "AMT_GOODS_PRICE" &&
    field.name !== "AMT_INCOME_TOTAL" &&
    field.min !== undefined &&
    numericValue < field.min
  ) {
    return `Enter a value of at least ${field.min}.`;
  }
  if (
    field.name !== "AMT_GOODS_PRICE" &&
    field.name !== "AMT_INCOME_TOTAL" &&
    field.max !== undefined &&
    numericValue > field.max
  ) {
    return `Enter a value no greater than ${field.max}.`;
  }
  if (
    (field.name === "AMT_GOODS_PRICE" ||
      field.name === "AMT_INCOME_TOTAL") &&
    numericValue <= 0
  ) {
    return "Enter an amount greater than 0.";
  }
  return undefined;
}

export function validateApplicantForm(
  values: ApplicantFormValues,
): ApplicantFormErrors {
  const errors: ApplicantFormErrors = {};
  for (const group of applicantFieldGroups) {
    for (const field of group.fields) {
      const error = validateApplicantField(field.name, values[field.name]);
      if (error) {
        errors[field.name] = error;
      }
    }
  }
  return errors;
}

export function toApplicantPayload(
  values: ApplicantFormValues,
): ApplicantPayload {
  const errors = validateApplicantForm(values);
  if (Object.keys(errors).length > 0) {
    throw new Error("Cannot create an applicant payload from invalid fields.");
  }

  const payload: ApplicantPayload = {
    AMT_CREDIT: null,
    AMT_GOODS_PRICE: null,
    AMT_INCOME_TOTAL: null,
    DAYS_EMPLOYED: null,
    NAME_EDUCATION_TYPE: null,
    OCCUPATION_TYPE: null,
    ORGANIZATION_TYPE: null,
    NAME_HOUSING_TYPE: null,
    EXT_SOURCE_1: null,
    DAYS_BIRTH: null,
    CODE_GENDER: null,
    FLAG_OWN_CAR: null,
    NAME_FAMILY_STATUS: null,
    DAYS_ID_PUBLISH: null,
  };
  for (const group of applicantFieldGroups) {
    for (const field of group.fields) {
      const value = values[field.name].trim();
      if (!value) {
        payload[field.name] = null;
      } else if (field.type === "select") {
        payload[field.name] = value;
      } else {
        const numericValue = Number(value);
        payload[field.name] =
          field.name === "DAYS_EMPLOYED" ||
          field.name === "DAYS_BIRTH" ||
          field.name === "DAYS_ID_PUBLISH"
            ? Math.round(-numericValue * 365.25)
            : numericValue;
      }
    }
  }
  return payload;
}
