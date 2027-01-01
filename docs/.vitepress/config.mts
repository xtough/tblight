import { defineConfig } from 'vitepress'

export default defineConfig({
  base: '/tblight/',
  title: 'Tourenbuch light',
  description: 'Lightweight SQLite-backed web climbing logbook',
  cleanUrls: true,
  ignoreDeadLinks: false,
  head: [
    ['meta', { name: 'google-site-verification', content: 'jmZNgmg7HTnJ2YQwWPlQ41M7I0vyV949Ke7DC1lqiAM' }]
  ],
  sitemap: {
    hostname: 'https://xtough.github.io/tblight/'
  },
  rewrites: {
    'en/:rest*': ':rest*',
  },

  themeConfig: {
    search: {
      provider: 'local',
      options: {
        locales: {
          de: {
            translations: {
              button: {
                buttonText: 'Suchen',
                buttonAriaLabel: 'Suchen',
              },
              modal: {
                noResultsText: 'Keine Ergebnisse für',
                resetButtonTitle: 'Suche zurücksetzen',
                footer: {
                  selectText: 'Auswählen',
                  navigateText: 'Navigieren',
                  closeText: 'Schließen',
                },
              },
            },
          },
        },
      },
    },
    socialLinks: [
      { icon: 'github', link: 'https://github.com/xtough/tblight' },
    ],
  },

  locales: {
    root: {
      label: 'English',
      lang: 'en',
      title: 'Tourenbuch light',
      description: 'Lightweight local climbing logbook powered by SQLite',
      themeConfig: {
        nav: [
          { text: 'Installation', link: '/installation' },
          { text: 'Getting Started', link: '/getting-started' },
          { text: 'User Guide', link: '/user-guide' },
          { text: 'Backup & Catalogs', link: '/backup-and-catalogs' },
          { text: 'TB6 Migration', link: '/migration' },
          { text: 'Releases', link: 'https://github.com/xtough/tblight/releases' },
        ],
        sidebar: [
          {
            text: 'Documentation',
            items: [
              { text: 'Overview', link: '/' },
              { text: 'Installation & Upgrades', link: '/installation' },
              { text: 'Getting Started', link: '/getting-started' },
              { text: 'User Guide', link: '/user-guide' },
              { text: 'Backup, Restore & Catalogs', link: '/backup-and-catalogs' },
              { text: 'Migrating from Tourenbuch VI', link: '/migration' },
            ],
          },
        ],
        footer: {
          message: 'Released under the BSD 3-Clause License.',
          copyright: 'Tourenbuch light — Independent open-source climbing logbook',
        },
      },
    },
    de: {
      label: 'Deutsch',
      lang: 'de',
      link: '/de/',
      title: 'Tourenbuch light',
      description: 'Schlankes lokales Klettertagebuch auf SQLite-Basis',
      themeConfig: {
        nav: [
          { text: 'Installation', link: '/de/installation' },
          { text: 'Erste Schritte', link: '/de/erste-schritte' },
          { text: 'Benutzerhandbuch', link: '/de/benutzerhandbuch' },
          { text: 'Sicherung & Kataloge', link: '/de/sicherung-und-kataloge' },
          { text: 'TB6-Migration', link: '/de/migration' },
          { text: 'Releases', link: 'https://github.com/xtough/tblight/releases' },
        ],
        sidebar: [
          {
            text: 'Dokumentation',
            items: [
              { text: 'Übersicht', link: '/de/' },
              { text: 'Installation & Updates', link: '/de/installation' },
              { text: 'Erste Schritte', link: '/de/erste-schritte' },
              { text: 'Benutzerhandbuch', link: '/de/benutzerhandbuch' },
              { text: 'Sicherung, Wiederherstellung & Kataloge', link: '/de/sicherung-und-kataloge' },
              { text: 'Umstieg von Tourenbuch VI', link: '/de/migration' },
            ],
          },
        ],
        outline: {
          label: 'Auf dieser Seite',
        },
        docFooter: {
          prev: 'Zurück',
          next: 'Weiter',
        },
        lastUpdated: {
          text: 'Zuletzt aktualisiert',
        },
        darkModeSwitchLabel: 'Darstellung',
        sidebarMenuLabel: 'Menü',
        returnToTopLabel: 'Nach oben',
        langMenuLabel: 'Sprache wechseln',
        footer: {
          message: 'Veröffentlicht unter der BSD-3-Clause-Lizenz.',
          copyright: 'Tourenbuch light — Unabhängiges Open-Source-Klettertagebuch',
        },
      },
    },
  },
})
