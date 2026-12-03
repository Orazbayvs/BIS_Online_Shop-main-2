import { Injectable, signal } from '@angular/core';

export type Language = 'en' | 'ru' | 'kk';

@Injectable({ providedIn: 'root' })
export class LanguageService {
  readonly language = signal<Language>('en');
  private translations: Record<string, string> = {};
  private requestId = 0;

  async initialize(): Promise<void> {
    const saved = localStorage.getItem('online-shop-language');
    const language: Language = saved === 'ru' || saved === 'kk' ? saved : 'en';
    await this.setLanguage(language);
  }

  async setLanguage(language: Language): Promise<void> {
    const requestId = ++this.requestId;
    let dictionary: Record<string, string> = {};

    if (language === 'ru') {
      dictionary = (await import('../i18n/ru')).translations;
    } else if (language === 'kk') {
      dictionary = (await import('../i18n/kk')).translations;
    }

    if (requestId !== this.requestId) return;
    this.translations = dictionary;
    this.language.set(language);
    localStorage.setItem('online-shop-language', language);
    document.documentElement.lang = language;
  }

  translate(value: string): string {
    const language = this.language();
    if (language === 'en') return value;
    const dictionary = this.translations;
    const availableCount = value.match(/^(\d+) available$/);
    if (availableCount) {
      return language === 'ru'
        ? `В наличии: ${availableCount[1]}`
        : `Қолжетімді: ${availableCount[1]}`;
    }
    if (!value.includes('<')) return dictionary[value] ?? value;
    return value.replace(/>(\s*)([^<>]*?\S)(\s*)</g, (_match, leading: string, text: string, trailing: string) => {
      return `>${leading}${dictionary[text] ?? text}${trailing}<`;
    });
  }

}
