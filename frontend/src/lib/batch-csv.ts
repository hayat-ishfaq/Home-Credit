export type BatchInputSchema = {
  variant: "standard" | "thin_file";
  features: string[];
  numeric_features: string[];
  categorical_features: string[];
  max_batch_size: number;
};

export type ValidBatchRow = {
  recordNumber: number;
  applicant: Record<string, string | number | null>;
};

export type InvalidBatchRow = {
  recordNumber: number;
  message: string;
};

export type ParsedBatchCsv = {
  rows: ValidBatchRow[];
  errors: InvalidBatchRow[];
  totalRows: number;
};

export class BatchCsvError extends Error {
  constructor(message: string) {
    super(message);
    this.name = "BatchCsvError";
  }
}

function parseRecords(contents: string): string[][] {
  const records: string[][] = [];
  let record: string[] = [];
  let field = "";
  let inQuotes = false;
  let quoteClosed = false;
  let fieldStarted = false;

  function finishField() {
    record.push(field);
    field = "";
    quoteClosed = false;
    fieldStarted = false;
  }

  function finishRecord() {
    finishField();
    records.push(record);
    record = [];
  }

  for (let index = 0; index < contents.length; index += 1) {
    const character = contents[index];

    if (inQuotes) {
      if (character === '"') {
        if (contents[index + 1] === '"') {
          field += '"';
          index += 1;
        } else {
          inQuotes = false;
          quoteClosed = true;
        }
      } else if (character === "\r" || character === "\n") {
        field += "\n";
        if (
          character === "\r" &&
          contents[index + 1] === "\n"
        ) {
          index += 1;
        }
      } else {
        field += character;
      }
      continue;
    }

    if (quoteClosed && character !== "," && character !== "\r" && character !== "\n") {
      throw new BatchCsvError(
        "A quoted CSV field must be followed by a comma or a new row.",
      );
    }
    if (character === ",") {
      finishField();
    } else if (character === "\r" || character === "\n") {
      finishRecord();
      if (character === "\r" && contents[index + 1] === "\n") {
        index += 1;
      }
    } else if (character === '"') {
      if (field.length > 0) {
        throw new BatchCsvError(
          "A quote appears inside an unquoted CSV field.",
        );
      }
      inQuotes = true;
      fieldStarted = true;
    } else {
      field += character;
      if (character.trim()) {
        fieldStarted = true;
      }
    }
  }

  if (inQuotes) {
    throw new BatchCsvError("The CSV ends inside a quoted field.");
  }
  if (fieldStarted || quoteClosed || field.length > 0 || record.length > 0) {
    finishRecord();
  }
  return records;
}

export function parseBatchCsv(
  input: string,
  schema: BatchInputSchema,
): ParsedBatchCsv {
  const expectedFeatures = new Set(schema.features);
  const numericFeatures = new Set(schema.numeric_features);
  const categoricalFeatures = new Set(schema.categorical_features);
  if (
    expectedFeatures.size !== schema.features.length ||
    numericFeatures.size + categoricalFeatures.size !== expectedFeatures.size ||
    [...numericFeatures].some((feature) => categoricalFeatures.has(feature)) ||
    [...expectedFeatures].some(
      (feature) =>
        !numericFeatures.has(feature) && !categoricalFeatures.has(feature),
    )
  ) {
    throw new BatchCsvError("The active model input schema is invalid.");
  }

  const records = parseRecords(input.replace(/^\uFEFF/, ""));
  if (!records.length) {
    throw new BatchCsvError("The CSV is empty.");
  }

  const headers = records[0].map((header) => header.trim());
  if (headers.some((header) => !header)) {
    throw new BatchCsvError("Every CSV column must have a header.");
  }
  if (new Set(headers).size !== headers.length) {
    throw new BatchCsvError("The CSV contains duplicate column headers.");
  }

  const headerSet = new Set(headers);
  const missing = schema.features.filter((feature) => !headerSet.has(feature));
  const unexpected = headers.filter((header) => !expectedFeatures.has(header));
  if (missing.length || unexpected.length) {
    const issues = [
      missing.length ? `Missing required columns: ${missing.join(", ")}.` : "",
      unexpected.length
        ? `Unexpected columns: ${unexpected.join(", ")}.`
        : "",
    ].filter(Boolean);
    throw new BatchCsvError(issues.join(" "));
  }

  const nonBlankRecords = records
    .slice(1)
    .filter((record) => record.some((value) => value.trim() !== ""));
  if (!nonBlankRecords.length) {
    throw new BatchCsvError("The CSV contains a header but no data rows.");
  }
  if (nonBlankRecords.length > schema.max_batch_size) {
    throw new BatchCsvError(
      `The CSV has ${nonBlankRecords.length} data rows; the limit is ${schema.max_batch_size}.`,
    );
  }

  const columnIndex = new Map(headers.map((header, index) => [header, index]));
  const rows: ValidBatchRow[] = [];
  const errors: InvalidBatchRow[] = [];

  nonBlankRecords.forEach((record, index) => {
    const recordNumber = index + 2;
    if (record.length !== headers.length) {
      errors.push({
        recordNumber,
        message: `Expected ${headers.length} columns but found ${record.length}.`,
      });
      return;
    }

    const applicant: ValidBatchRow["applicant"] = {};
    for (const feature of schema.features) {
      const rawValue = record[columnIndex.get(feature) ?? -1]?.trim() ?? "";
      if (!rawValue) {
        applicant[feature] = null;
      } else if (numericFeatures.has(feature)) {
        const numericValue = Number(rawValue);
        if (!Number.isFinite(numericValue)) {
          errors.push({
            recordNumber,
            message: `Column ${feature} must contain a finite number or be blank.`,
          });
          return;
        }
        applicant[feature] = numericValue;
      } else {
        applicant[feature] = rawValue;
      }
    }
    rows.push({ recordNumber, applicant });
  });

  return { rows, errors, totalRows: nonBlankRecords.length };
}

function exportCell(value: string | number | null): string {
  const raw = value === null ? "" : String(value);
  const safe = /^[\u0000-\u0020]*[=+\-@]/.test(raw) ? `'${raw}` : raw;
  return `"${safe.replace(/"/g, '""')}"`;
}

export function serializeCsv(
  headers: string[],
  rows: Array<Array<string | number | null>>,
): string {
  return [headers, ...rows]
    .map((row) => row.map(exportCell).join(","))
    .join("\r\n");
}
