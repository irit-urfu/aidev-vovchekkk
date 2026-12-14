/**
 * Модуль локализации (НФТ-39). Для MVP активен русский язык; структура готова
 * к добавлению новых локалей без переработки компонентов.
 */

const ru = {
  appName: 'TripFlow',
  loading: 'Загрузка…',
  close: 'Закрыть',
  help: 'Нужна помощь? support@tripflow.app',

  // Э-1 Вход и регистрация
  authTitle: 'Вход в TripFlow',
  authSub: 'Совместное планирование поездок',
  tabLogin: 'Вход',
  tabRegister: 'Регистрация',
  login: 'Логин',
  email: 'Email',
  password: 'Пароль',
  passwordHint: 'Пароль: от 12 до 128 символов',
  passwordRecovery: 'Восстановление пароля в текущей версии недоступно',
  signIn: 'Войти в TripFlow',
  signUp: 'Создать аккаунт',
  noAccount: 'Нет аккаунта?',
  haveAccount: 'Уже есть аккаунт?',
  signOut: 'Выйти',
  legal: 'Нажимая «Войти», вы принимаете правила сервиса и политику конфиденциальности',

  // Э-2 Дашборд поездок
  trips: 'Мои поездки',
  tripsSub: 'Все ваши поездки',
  newTrip: 'Новая поездка',
  newTripCta: 'Новая поездка',
  openTrip: 'Открыть поездку',
  emptyTrips: 'Пока нет поездок. Создайте первую поездку.',
  owner: 'Владелец',
  editor: 'Редактор',
  membersCount: 'участников',
  invitesBanner: 'У вас {n} входящее приглашение в поездку',
  invitesBannerFrom: 'От владельца {owner} — «{title}»',
  open: 'Открыть',

  // Э-3 Создание поездки
  createTripTitle: 'Новая поездка',
  createTripSub: 'Заполните название, город и даты — TripFlow создаст дни автоматически.',
  tripTitle: 'Название поездки',
  city: 'Город назначения',
  cityPlaceholder: 'Например: Рим, Италия',
  startDate: 'Дата начала',
  endDate: 'Дата окончания',
  tripDurationHint: 'Длительность поездки — от 1 до 60 дней',
  create: 'Создать поездку',
  cancel: 'Отмена',
  citySearch: 'Найти город',

  // Э-4 Расписание дня
  back: 'К поездкам',
  schedule: 'Расписание',
  map: 'Карта',
  catalog: 'Каталог',
  day: 'День',
  activities: 'активностей',
  versionSaved: 'Версия дня {n} · сохраняется автоматически',
  addActivity: 'Добавить активность',
  noActivities: 'В этот день пока нет активностей',
  poi: 'Место из каталога',
  customPlace: 'Пользовательское место',
  outsideCity: 'Вне города',
  visitTime: 'Время',
  moveUp: 'Поднять',
  moveDown: 'Опустить',
  remove: 'Удалить',
  addToDay: 'В день',

  // Э-5 Карта
  searchPois: 'Найти места рядом',
  zoomIn: 'Приблизьте карту для поиска мест',
  mapUnavailable: 'Карта временно недоступна. Работайте в текстовом режиме',
  fitBounds: 'FitBounds',
  openSchedule: 'Открыть расписание',
  places: 'мест',

  // Э-6 Каталог мест
  catalogTitle: 'Каталог мест',
  catalogSub: 'Сохранённые места поездки и поиск по карте OSM',
  saved: 'Сохранённые',
  searchByMap: 'Поиск по карте',
  savedPlaces: 'Сохранённые места',
  saveCustomPlace: 'Сохранить пользовательское место',
  noPlaces: 'В поездке пока нет мест',
  placeName: 'Название места',
  latitude: 'Широта',
  longitude: 'Долгота',
  inSchedule: 'в расписании',

  // Э-7 Участники
  membersTitle: 'Участники поездки',
  invite: 'Пригласить',
  inviteByLogin: 'Логин пользователя',
  membersSection: 'Участники',
  ownerNote: 'Выйти нельзя — доступно только удаление поездки (БП-3).',
  exclude: 'Исключить',
  sentInvites: 'Отправленные приглашения',
  pendingAnswer: 'Ожидает ответа',
  revoke: 'Отозвать',
  leave: 'Выйти из поездки',

  // Э-8 Входящие приглашения
  invites: 'Приглашения',
  invitesTitle: 'Входящие приглашения',
  invitesSub: 'Приглашения в поездки от других пользователей',
  newBadge: 'новое',
  inviteFrom: 'приглашает в поездку',
  awaitingDecision: 'Ожидает решения',
  accept: 'Принять',
  reject: 'Отклонить',
  inviteMore: 'Поездка появится в списке «Мои поездки»',
  inviteRemain: 'Осталось {n} из 30 (БП-3)',
  emptyInvites: 'Нет новых приглашений.',

  // Э-9 Сквозные диалоги
  deleteTripTitle: 'Удалить поездку «{title}»?',
  deleteTripMessage:
    'Поездка, расписание по дням, сохранённые места и состав участников будут удалены безвозвратно. Отменить это действие невозможно (БП-9).',
  deleteConfirm: 'Удалить безвозвратно',

  // Общие сообщения и тосты
  errorTitle: 'Не удалось выполнить действие',
  validationTitle: 'Проверьте введённые данные',
  retryHint: 'Проверьте подключение и повторите попытку',
  offlineHint: 'Нет связи с сервером',
  offlineBanner: 'Нет соединения — изменения могут не сохраниться',
  toastTripCreated: 'Поездка создана',
  toastTripDeleted: 'Поездка удалена',
  toastInviteSent: 'Приглашение отправлено',
  toastAccepted: 'Приглашение принято',
  toastRejected: 'Приглашение отклонено',
  toastRevoked: 'Приглашение отозвано',
  toastRemoved: 'Участник исключён',
  toastLeft: 'Вы вышли из поездки',
  toastPlaceSaved: 'Место сохранено',
  toastPlaceDeleted: 'Место удалено',
  toastActivityAdded: 'Активность добавлена',
  toastActivityDeleted: 'Активность удалена',
  toastSaved: 'Изменения сохранены',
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

export function t(key: keyof Dictionary, params?: Record<string, string | number>): string {
  const dictionary = dictionaries[currentLocale] ?? ru;
  let value: string = dictionary[key] ?? ru[key];
  if (params !== undefined) {
    for (const [name, replacement] of Object.entries(params)) {
      value = value.replace(new RegExp(`\\{${name}\\}`, 'g'), String(replacement));
    }
  }
  return value;
}
