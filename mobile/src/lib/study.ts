/** Study mode: task timings for the usability sessions (thesis Section 4.9.4), compared with the paper process.
 * Off by default and only offered to Kader and officers. Records stay on this device and hold no child names or IDs:
 * participant code, task, start, end, seconds, taps and whether the task was completed. */
import AsyncStorage from '@react-native-async-storage/async-storage';
import { useCallback, useEffect } from 'react';
import { Platform, Share } from 'react-native';

export type StudyTask = 'register_child' | 'record_measurement' | 'report_symptoms' | 'locker_pickup' | 'find_next_visit';

export interface StudyRecord {
  participant: string;
  task: StudyTask;
  start: string;
  end: string;
  seconds: number;
  taps: number;
  completed: boolean;
}

const KEY = { on: 'nutrisense.study.on', participant: 'nutrisense.study.participant', records: 'nutrisense.study.records' };

let enabled = false;
let participant = '';
let active: { task: StudyTask; start: number; taps: number } | null = null;

/** Read the saved switch and participant code (called once when the app starts). */
export async function loadStudy(): Promise<{ enabled: boolean; participant: string }> {
  try {
    enabled = (await AsyncStorage.getItem(KEY.on)) === '1';
    participant = (await AsyncStorage.getItem(KEY.participant)) ?? '';
  } catch {
    enabled = false;
  }
  return { enabled, participant };
}

export async function setStudy(on: boolean, code: string): Promise<void> {
  enabled = on && !!code.trim();
  participant = code.trim().toUpperCase();
  if (!enabled) active = null;
  await AsyncStorage.setItem(KEY.on, enabled ? '1' : '0');
  await AsyncStorage.setItem(KEY.participant, participant);
}

export async function getRecords(): Promise<StudyRecord[]> {
  try {
    return JSON.parse((await AsyncStorage.getItem(KEY.records)) ?? '[]') as StudyRecord[];
  } catch {
    return [];
  }
}

export async function clearRecords(): Promise<void> {
  await AsyncStorage.removeItem(KEY.records);
}

/** Every touch on the app counts as a tap for the task in progress. */
export function studyTap(): void {
  if (active) active.taps += 1;
}

function begin(task: StudyTask): void {
  if (!enabled || !participant) return;
  if (active) void finish(false);
  active = { task, start: Date.now(), taps: 0 };
}

async function finish(completed: boolean): Promise<void> {
  if (!active) return;
  const a = active;
  active = null;
  const end = Date.now();
  const rec: StudyRecord = {
    participant,
    task: a.task,
    start: new Date(a.start).toISOString(),
    end: new Date(end).toISOString(),
    seconds: Math.round((end - a.start) / 100) / 10,
    taps: a.taps,
    completed,
  };
  const all = await getRecords();
  await AsyncStorage.setItem(KEY.records, JSON.stringify([...all, rec]));
}

/** Times a task from when its screen opens. Call the returned function when the save or confirm succeeds; leaving the
 * screen first records the task as not completed. Does nothing unless study mode is on. */
export function useStudyTask(task: StudyTask): () => void {
  useEffect(() => {
    begin(task);
    return () => {
      if (active?.task === task) void finish(false);
    };
  }, [task]);
  return useCallback(() => {
    if (active?.task === task) void finish(true);
  }, [task]);
}

export function toCsv(rows: StudyRecord[]): string {
  const head = 'participant,task,start,end,seconds,taps,completed';
  return [head, ...rows.map((r) => [r.participant, r.task, r.start, r.end, r.seconds, r.taps, r.completed ? 'yes' : 'no'].join(','))].join('\n');
}

/** Hand the records to the share sheet (on the web: download a CSV file). */
export async function exportCsv(): Promise<number> {
  const rows = await getRecords();
  const csv = toCsv(rows);
  const name = `nutrisense-study-${new Date().toISOString().slice(0, 10)}.csv`;
  if (Platform.OS === 'web') {
    const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv' }));
    const a = document.createElement('a');
    a.href = url;
    a.download = name;
    a.click();
    URL.revokeObjectURL(url);
  } else {
    await Share.share({ message: csv, title: name });
  }
  return rows.length;
}
