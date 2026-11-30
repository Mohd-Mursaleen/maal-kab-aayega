// Historical inbox decorations. Live turns and every agent line come from the API.
export const chats = [
  { id: 'owner', name: 'Maal Kab Aayega', avatar: 'bot', preview: 'Aaj ka hisaab', pinned: true, time: '10:42' },
  { id: 'gupta', name: 'Gupta Steel', preview: 'kal pakka sir', unread: 8, time: '10:40' },
  { id: 'sharma', name: 'Sharma Fasteners', preview: 'sir nut kal subah nikalenge', unread: 6, time: '10:36' },
  { id: 'patel', name: 'Patel Packaging', preview: 'kal bhej dunga', unread: 3, time: '10:30' },
  { id: 'store', name: 'Gate (Shankar)', preview: 'Gate pe gaadi aayi?', time: '10:24' },
  { id: 'transport', name: 'Pune Transport', preview: 'Driver ka number bhejta hoon', time: '09:58' },
  { id: 'accounts', name: 'Factory Accounts', avatar: 'manager', preview: 'November ka hisaab', time: '09:45' },
  { id: 'family', name: 'Verma Parivaar', preview: 'Chai pe milte hain ☕', time: '09:18' },
]
export const searchResults = [['sharma', '26 Nov'], ['gupta', '24 Nov'], ['patel', '21 Nov']]
export const chatName = id => chats.find(chat => chat.id === id)?.name || id
