// Fixed local display periods, not forecasts or astronomical calculations.
export function lightPeriod(hour) {
  if (!Number.isInteger(hour) || hour < 0 || hour > 23) throw Error('本机小时无效');
  return hour < 5 || hour >= 20 ? 'dark' : hour < 8 ? 'dawn' : hour < 17 ? 'day' : 'sunset';
}

export const lightLabels = {
  auto: '随时间',
  dawn: '晨曦',
  day: '白昼',
  sunset: '晚霞',
  dark: '星夜',
};
export function chosenLight(hour, choice) {
  return choice && Object.hasOwn(lightLabels, choice) && choice !== 'auto'
    ? choice
    : lightPeriod(hour);
}

export function otherModels(state) {
  const { models, selected } = state;
  const items = [];
  for (let k = 1; k < models.length; k++) {
    const i = (selected + k) % models.length;
    if (models[i].limit !== null) items.push(i);
  }
  return items.slice(0, 2);
}

export function percentText(b) {
  if (!b) return '未设';
  if (b.over) return '已超';
  if (!b.remaining) return '用完';
  return b.percent ? b.percent + '%' : '<1%';
}
