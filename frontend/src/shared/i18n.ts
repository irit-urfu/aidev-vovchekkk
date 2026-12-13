/**
 * Модуль локализации (НФТ-39). Для MVP активен русский язык; структура готова
 * к добавлению новых локалей без переработки компонентов.
 */

const ru = {
  appName: 'TripFlow',
  loading: 'Загрузка…',
  authTitle: 'Вход и регистрация',
  login: 'Логин',
  email: 'Email',
  password: 'Пароль',
  passwordHint: 'Пароль: от 12 до 128 символов',
  signIn: 'Войти',
  signUp: 'Зарегистрироваться',
  signOut: 'Выйти',
  registerHint: 'Нет учётной записи? Зарегистрируйтесь',
  loginHint: 'Уже есть учётная запись? Войдите',
  trips: 'Мои поездки',
  invites: 'Входящие приглашения',
  newTrip: 'Новая поездка',
  tripTitle: 'Название поездки',
  city: 'Город',
  citySearch: 'Найти город',
  startDate: 'Дата начала',
  endDate: 'Дата окончания',
  save: 'Сохранить',
  cancel: 'Отмена',
  create: 'Создать',
  rename: 'Переименовать',
  remove: 'Удалить',
  deleteTrip: 'Удалить поездку',
  confirmDelete: 'Удаление поездки необратимо. Удалить?',
  emptyTrips: 'Пока нет поездок. Создайте первую поездку.',
  schedule: 'Расписание',
  map: 'Карта',
  places: 'Места',
  members: 'Участники',
  day: 'День',
  noActivities: 'В этот день пока нет активностей',
  addPlace: 'Добавить место в день',
  visitTime: 'Время',
  moveUp: 'Вверх',
  moveDown: 'Вниз',
  addActivity: 'Добавить',
  customPlace: 'Своё место',
  placeName: 'Название места',
  latitude: 'Широта',
  longitude: 'Долгота',
  invite: 'Пригласить',
  inviteByLogin: 'Логин участника',
  pendingInvites: 'Ожидают приглашения',
  accept: 'Принять',
  reject: 'Отклонить',
  revoke: 'Отозвать',
  leave: 'Выйти из поездки',
  exclude: 'Исключить',
  owner: 'Владелец',
  editor: 'Редактор',
  searchPois: 'Найти места рядом',
  zoomIn: 'Приблизьте карту для поиска мест',
  mapUnavailable: 'Карта временно недоступна. Работайте в текстовом режиме',
  noPlaces: 'В поездке пока нет мест',
  errorTitle: 'Не удалось выполнить действие',
  validationTitle: 'Проверьте введённые данные',
  retryHint: 'Проверьте подключение и повторите попытку',
  offlineHint: 'Нет связи с сервером',
  back: 'Назад',
};

export type Dictionary = typeof ru;

const dictionaries: Record<string, Dictionary> = { ru };
let currentLocale = 'ru';

export function setLocale(locale: string): void {
  if (dictionaries[locale] !== undefined) {
    currentLocale = locale;
  }
}

export function getLocale(): string {
  return currentLocale;
}

export function t(key: keyof Dictionary): string {
  const dictionary = dictionaries[currentLocale] ?? ru;
  return dictionary[key] ?? ru[key];
}
