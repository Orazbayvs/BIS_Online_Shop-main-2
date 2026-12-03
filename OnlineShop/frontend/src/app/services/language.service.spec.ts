import { LanguageService } from './language.service';

describe('LanguageService', () => {
  beforeEach(() => {
    localStorage.removeItem('online-shop-language');
    document.documentElement.lang = 'en';
  });

  it('switches languages, translates text, and persists the selection', async () => {
    const language = new LanguageService();

    expect(language.translate('Home')).toBe('Home');

    await language.setLanguage('ru');
    expect(language.translate('Home')).toBe('Главная');
    expect(language.translate('<p>Home</p>')).toBe('<p>Главная</p>');
    expect(localStorage.getItem('online-shop-language')).toBe('ru');
    expect(document.documentElement.lang).toBe('ru');

    await language.setLanguage('kk');
    expect(language.translate('Home')).toBe('Басты бет');
    expect(localStorage.getItem('online-shop-language')).toBe('kk');
    expect(document.documentElement.lang).toBe('kk');
  });

  it('restores a saved language and falls back to English for untranslated text', async () => {
    localStorage.setItem('online-shop-language', 'ru');

    const language = new LanguageService();
    await language.initialize();

    expect(language.language()).toBe('ru');
    expect(language.translate('Unknown product name')).toBe('Unknown product name');
  });
});
