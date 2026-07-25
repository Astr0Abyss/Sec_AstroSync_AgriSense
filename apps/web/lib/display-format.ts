type DisplayNumber = string | number;

const bdtNumberFormatter = new Intl.NumberFormat("en-BD", {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

const calendarDateFormatter = new Intl.DateTimeFormat("en-BD", {
  dateStyle: "medium",
});

const monthDayFormatter = new Intl.DateTimeFormat("en-BD", {
  day: "numeric",
  month: "long",
});

export function formatBdtNumber(value: DisplayNumber): string {
  const numeric = Number(value);
  return Number.isFinite(numeric) ? bdtNumberFormatter.format(numeric) : String(value);
}

export function formatBdt(value: DisplayNumber): string {
  return `BDT ${formatBdtNumber(value)}`;
}

export function formatPercent(value: DisplayNumber): string {
  return `${formatBdtNumber(value)}%`;
}

export function formatCalendarDate(value: string): string {
  const dateOnly = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
  if (dateOnly) {
    const [, year, month, day] = dateOnly;
    const date = new Date(Number(year), Number(month) - 1, Number(day));
    return Number.isNaN(date.getTime()) ? value : calendarDateFormatter.format(date);
  }

  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : calendarDateFormatter.format(date);
}

export function formatMonthDay(value: string): string {
  const match = /^(\d{2})-(\d{2})$/.exec(value);
  if (!match) return value;

  const [, month, day] = match;
  const date = new Date(2000, Number(month) - 1, Number(day));
  if (
    date.getMonth() !== Number(month) - 1 ||
    date.getDate() !== Number(day)
  ) {
    return value;
  }
  return monthDayFormatter.format(date);
}

export function formatTimingWindow(value: string): string {
  return value
    .replace(/\b\d{4}-\d{2}-\d{2}\b/g, (date) => formatCalendarDate(date))
    .replace(/\b\d{2}-\d{2}\b/g, (date) => formatMonthDay(date));
}
