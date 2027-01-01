// In-memory summaries only. The iframe may be reopened after a learner edits
// the board. No project paths, source files, net lists or chat text are saved.
export function observation(r) {
  if (
    !r?.liveCheck ||
    !r.trainingOnly ||
    !r.stack?.rightCopy ||
    ![2, 4, 6].includes(r.exercise) ||
    !r.document ||
    !r.snapshot
  )
    return null;
  return {
    document: r.document,
    snapshot: r.snapshot,
    exercise: r.exercise,
    ratlines: r.ratlines,
    pcbDrcGroups: r.pcbDrcGroups,
    layerList: r.stack.layersUsed.map((n) => 'L' + n).join('+'),
    filled: r.stack.planes
      .filter((p) => p.filled)
      .map((p) => 'L' + p.layer + ' ' + p.net)
      .sort()
      .join(' / '),
  };
}

export function followPractice() {
  const previous = new Map();
  return (r) => {
    const now = observation(r);
    if (!now) return r;
    const last = previous.get(r.exercise) ?? null;
    previous.set(now.exercise, now);
    return { ...r, previous: last };
  };
}

export function describeChange(last, r) {
  const now = observation(r);
  if (!now) return '请先核对实训题和副本，再做比较。';
  if (!last) return '本次读板作为起点。改完再查同一份练习。';
  if (last.exercise !== now.exercise || last.document !== now.document)
    return '已换工程，这次不与之前的作业比较。';
  if (last.snapshot === now.snapshot) return '同一份练习，检查结果未变。';
  const parts = [
    '飞线 ' + last.ratlines + ' → ' + now.ratlines,
    'DRC ' + last.pcbDrcGroups + ' → ' + now.pcbDrcGroups,
  ];
  if (last.layerList !== now.layerList)
    parts.push(r.target + ' ' + (last.layerList || '无') + ' → ' + (now.layerList || '无'));
  if (last.filled !== now.filled) parts.push('已填充 ' + (now.filled || '无'));
  return '同板对比　' + parts.join('　');
}
