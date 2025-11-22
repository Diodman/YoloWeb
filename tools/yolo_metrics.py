import argparse
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, List, Tuple


DB_PATH_DEFAULT = Path('instance') / 'yolo_sentinel.db'


def _connect(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    return conn


def _time_threshold(seconds: int) -> str:
    dt = datetime.utcnow() - timedelta(seconds=seconds)
    # SQLite expects ISO8601; stored timestamps from SQLAlchemy default are UTC naive
    return dt.strftime('%Y-%m-%d %H:%M:%S')


def count_detections(conn: sqlite3.Connection, seconds: int, camera_id: Optional[int] = None) -> int:
    ts = _time_threshold(seconds)
    if camera_id is None:
        row = conn.execute(
            'SELECT COUNT(*) AS cnt FROM detection WHERE timestamp >= ?',
            (ts,),
        ).fetchone()
    else:
        row = conn.execute(
            'SELECT COUNT(*) AS cnt FROM detection WHERE timestamp >= ? AND camera_id = ?',
            (ts, camera_id),
        ).fetchone()
    return int(row['cnt'] if row and row['cnt'] is not None else 0)


def count_by_class(conn: sqlite3.Connection, seconds: int, class_name: str) -> int:
    ts = _time_threshold(seconds)
    row = conn.execute(
        'SELECT COUNT(*) AS cnt FROM detection WHERE timestamp >= ? AND LOWER(object_type) = LOWER(?)',
        (ts, class_name),
    ).fetchone()
    return int(row['cnt'] if row and row['cnt'] is not None else 0)


def count_vehicles(conn: sqlite3.Connection, seconds: int) -> int:
    ts = _time_threshold(seconds)
    vehicle_classes = (
        'car','truck','bus','motorcycle','bicycle','train','boat','airplane'
    )
    placeholders = ','.join(['?'] * len(vehicle_classes))
    row = conn.execute(
        f'SELECT COUNT(*) AS cnt FROM detection WHERE timestamp >= ? AND LOWER(object_type) IN ({placeholders})',
        (ts, *vehicle_classes),
    ).fetchone()
    return int(row['cnt'] if row and row['cnt'] is not None else 0)


def last_detections(conn: sqlite3.Connection, limit: int) -> List[sqlite3.Row]:
    rows = conn.execute(
        'SELECT id, camera_id, object_type, confidence, timestamp FROM detection ORDER BY timestamp DESC LIMIT ?',
        (limit,),
    ).fetchall()
    return list(rows)


def per_camera_counts(conn: sqlite3.Connection, seconds: int) -> List[Tuple[int, int]]:
    ts = _time_threshold(seconds)
    rows = conn.execute(
        'SELECT camera_id, COUNT(*) AS cnt FROM detection WHERE timestamp >= ? GROUP BY camera_id ORDER BY camera_id',
        (ts,),
    ).fetchall()
    return [(int(r['camera_id']), int(r['cnt'])) for r in rows]


def print_table(title: str, lines: List[str]) -> None:
    print(title)
    for line in lines:
        print(line)


def main():
    parser = argparse.ArgumentParser(description='YOLO terminal metrics (for Sampler).')
    parser.add_argument('--db', default=str(DB_PATH_DEFAULT), help='Path to SQLite DB file')
    sub = parser.add_subparsers(dest='cmd', required=True)

    p_total = sub.add_parser('total', help='Print total detections in the last N seconds')
    p_total.add_argument('--seconds', type=int, default=60)
    p_total.add_argument('--camera', type=int, default=None)

    p_people = sub.add_parser('people', help='Print people detections in the last N seconds')
    p_people.add_argument('--seconds', type=int, default=60)

    p_vehicles = sub.add_parser('vehicles', help='Print vehicle detections in the last N seconds')
    p_vehicles.add_argument('--seconds', type=int, default=60)

    p_last = sub.add_parser('last', help='Print last detections (compact text)')
    p_last.add_argument('--limit', type=int, default=10)

    p_percam = sub.add_parser('per-camera', help='Print per-camera counts (compact text)')
    p_percam.add_argument('--seconds', type=int, default=60)

    args = parser.parse_args()
    db_path = Path(args.db)
    if not db_path.exists():
        print('0' if args.cmd in {'total', 'people', 'vehicles'} else 'DB not found')
        return

    with _connect(db_path) as conn:
        if args.cmd == 'total':
            print(count_detections(conn, args.seconds, args.camera))
        elif args.cmd == 'people':
            # people are stored as object_type == 'person'
            ts = _time_threshold(args.seconds)
            row = conn.execute(
                'SELECT COUNT(*) AS cnt FROM detection WHERE timestamp >= ? AND LOWER(object_type) = ? ',
                (ts, 'person'),
            ).fetchone()
            print(int(row['cnt'] if row and row['cnt'] is not None else 0))
        elif args.cmd == 'vehicles':
            print(count_vehicles(conn, args.seconds))
        elif args.cmd == 'last':
            rows = last_detections(conn, args.limit)
            lines = []
            for r in rows:
                ts = r['timestamp']
                ts_str = ts if isinstance(ts, str) else str(ts)
                lines.append(f"#{r['id']} cam={r['camera_id']} {r['object_type']} {r['confidence']:.2f} @ {ts_str}")
            if not lines:
                lines = ['No detections yet']
            print('\n'.join(lines))
        elif args.cmd == 'per-camera':
            pairs = per_camera_counts(conn, args.seconds)
            if not pairs:
                print('No activity in the selected window')
            else:
                width = max(6, max(len(str(cid)) for cid, _ in pairs))
                lines = [f"camera{' ' * (width-6)} | count"]
                lines.append('-' * (width + 9))
                for cid, cnt in pairs:
                    lines.append(f"{str(cid).ljust(width)} | {cnt}")
                print('\n'.join(lines))


if __name__ == '__main__':
    main()












