/**
 * Dataset metric marks, drawn for DataMentor.
 *
 * Every mark is built from the same three primitives taken from the brand mark:
 * a straight bar, a filled node, and a sweep arc that carries the pinwheel
 * curvature of the logo. Geometry lives in data so the same numbers can be
 * rendered by the app and by tools/check_dataset_marks.py.
 */

export type MarkGeometry = {
  /** Stroked path data on a 24x24 grid. */
  paths: string[];
  /** Filled dots as [cx, cy, radius]. */
  dots?: [number, number, number][];
};

export type MarkName =
  | 'rows'
  | 'columns'
  | 'numeric'
  | 'categorical'
  | 'datetime'
  | 'missing'
  | 'duplicates'
  | 'memory';

export const DATASET_MARKS: Record<MarkName, MarkGeometry> = {
  rows: {
    paths: [
      'M6.5 4.5h11a2 2 0 0 1 2 2v11a2 2 0 0 1-2 2h-11a2 2 0 0 1-2-2v-11a2 2 0 0 1 2-2Z',
      'M4.5 9.5H19.5',
      'M4.5 14.5H19.5',
    ],
  },
  columns: {
    paths: [
      'M6.5 4.5h11a2 2 0 0 1 2 2v11a2 2 0 0 1-2 2h-11a2 2 0 0 1-2-2v-11a2 2 0 0 1 2-2Z',
      'M9.5 4.5V19.5',
      'M14.5 4.5V19.5',
    ],
  },
  numeric: {
    paths: ['M4.5 18.5H19.5', 'M8 18.5V13', 'M12 18.5V7.5', 'M16 18.5V10.5'],
  },
  categorical: {
    paths: ['M10 7H19', 'M10 12H14.5', 'M10 17H17'],
    dots: [
      [6, 7, 1.7],
      [6, 12, 1.7],
      [6, 17, 1.7],
    ],
  },
  datetime: {
    paths: ['M19 12A7 7 0 1 1 12 5'],
    dots: [[16.9, 7.1, 1.6]],
  },
  missing: {
    paths: ['M11 4.5H6.5a2 2 0 0 0-2 2v11a2 2 0 0 0 2 2h11a2 2 0 0 0 2-2V9.5'],
    dots: [[16.4, 7.1, 1.8]],
  },
  duplicates: {
    paths: ['M4.5 9.5H16.5', 'M7.5 14.5H19.5'],
  },
  memory: {
    paths: [
      'M14 4.8A7.5 7.5 0 0 1 19.2 10',
      'M19.2 14A7.5 7.5 0 0 1 14 19.2',
      'M10 19.2A7.5 7.5 0 0 1 4.8 14',
      'M4.8 10A7.5 7.5 0 0 1 10 4.8',
    ],
    dots: [[12, 12, 2]],
  },
};

type DataMarkProps = {
  name: MarkName;
  className?: string;
};

export function DataMark({ name, className }: DataMarkProps) {
  const geometry = DATASET_MARKS[name];
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.5}
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
      role="img"
      aria-label={name}
    >
      {geometry.paths.map((d) => (
        <path key={d} d={d} />
      ))}
      {geometry.dots?.map(([cx, cy, r]) => (
        <circle key={`${cx}-${cy}`} cx={cx} cy={cy} r={r} fill="currentColor" stroke="none" />
      ))}
    </svg>
  );
}
