// Every Roman Urdu string on the worker screens, next to the English it goes with (REQ-UI-2,
// NFR-USE-1). To correct a wording, change it here: nothing else needs editing.
//
// Roman Urdu also lives in two other places, because the server sends it:
//   trade names             backend/seeds/catalog.sql
//   notification messages   backend/app/services/notification_templates.py

export interface Label {
  en: string
  ur: string
}

const l = (en: string, ur: string): Label => ({ en, ur })

export const L = {
  // Tabs at the bottom of a phone: keep the Roman Urdu under 13 letters.
  tabFeed: l('Find work', 'Naye kaam'),
  tabBids: l('My bids', 'Meri bids'),
  tabSaved: l('Saved', 'Saved'),
  tabBookings: l('Bookings', 'Mere kaam'),
  tabProfile: l('Profile', 'Meri profile'),

  // Screen titles
  feedTitle: l('Find work', 'Kaam dhoondein'),
  bidsTitle: l('My bids', 'Meri bids'),
  savedTitle: l('Saved jobs', 'Mehfooz kiye hue kaam'),
  bookingsTitle: l('Bookings', 'Meri bookings'),
  profileTitle: l('Profile', 'Meri profile'),

  // Registration: choosing a side
  iDoTheWork: l('I do the work', 'Mujhe kaam karna hai'),

  // Find work
  allTrades: l('All trades', 'Sab kaam'),
  yourTrades: l('Your trades', 'Aap ke hunar'),
  editProfile: l('Edit profile', 'Profile badlein'),
  offline: l(
    'You’re offline, so customers can’t send you direct requests',
    'Aap offline hain, is liye customer aap ko request nahi bhej sakte',
  ),
  change: l('Change', 'Badlein'),
  noTrades: l('Add your trades to see jobs', 'Kaam dekhne ke liye apna hunar daalein'),
  addTrades: l('Add trades', 'Hunar daalein'),
  noJobs: l('No open jobs right now', 'Abhi koi kaam nahi hai'),
  noJobsBody: l('New jobs in your trades will show up here', 'Naye kaam yahan nazar aayenge'),
  budgetOpen: l('Budget open', 'Rate aap batayein'),
  sentToYou: l('Sent to you', 'Aap ke liye'),
  bidSent: l('Bid sent', 'Bid bhej di'),

  // Job page and bid form
  budget: l('Budget', 'Customer ka budget'),
  openToOffers: l('Open to offers', 'Rate aap batayein'),
  location: l('Location', 'Jagah'),
  address: l('Address', 'Pata'),
  sendBid: l('Send a bid', 'Bid bhejein'),
  submitBid: l('Send bid', 'Bid bhejein'),
  yourPrice: l('Your price', 'Aap ka rate'),
  fee: l('Fee', 'Rate kis hisaab se'),
  wholeJob: l('Whole job', 'Poora kaam'),
  perHour: l('Per hour', 'Fi ghanta'),
  canComeIn: l('Can come in', 'Kitni dair mein aayenge'),
  note: l('Note', 'Paighaam'),
  optional: l('Optional', 'Zaroori nahi'),
  willHear: l('You’ll hear back if it’s accepted', 'Bid qabool hui to aap ko bata diya jayega'),
  viewBooking: l('View booking', 'Booking dekhein'),
  saveForLater: l('Save for later', 'Rakh lein'),
  saved: l('Saved', 'Mehfooz'),
  decline: l('Decline', 'Mana karein'),
  declineTitle: l('Decline this request?', 'Kya aap yeh kaam mana kar rahe hain?'),
  reason: l('Reason', 'Wajah'),
  notNow: l('Not now', 'Abhi nahi'),
  declined: l('Request declined', 'Kaam mana kar diya'),
  errPrice: l('Enter your price', 'Apna rate likhein'),
  errPriceRange: l('Enter Rs 1 to 10,000,000', 'Rs 1 se 10,000,000 tak likhein'),
  errArrival: l('Choose when you can come', 'Batayein aap kab aa sakte hain'),

  // My bids
  all: l('All', 'Sab'),
  pending: l('Pending', 'Intezaar'),
  accepted: l('Accepted', 'Qabool'),
  notChosen: l('Not chosen', 'Nahi chuni gayi'),
  jobCancelled: l('Job cancelled', 'Kaam cancel'),
  yourBid: l('Your bid', 'Aap ki bid'),
  customerAsks: l('The customer asks for a lower price', 'Customer kam rate chahta hai'),
  agree: l('Agree', 'Manzoor hai'),
  agreeTitle: l('Agree to this price?', 'Kya yeh rate manzoor hai?'),
  newPrice: l('New price', 'Naya rate'),
  sendPrice: l('Send price', 'Rate bhejein'),
  keepPrice: l('Keep my price', 'Mera rate wohi hai'),
  priceOnlyDown: l('You can’t raise it again', 'Baad mein rate barha nahi sakte'),
  errBetween: l('Enter a price in between', 'Darmiyan ka rate likhein'),
  answerSent: l('Answer sent', 'Jawab bhej diya'),
  noBids: l('No bids yet', 'Abhi koi bid nahi'),
  noPending: l('No pending bids', 'Koi bid intezaar mein nahi'),
  noAccepted: l('No accepted bids yet', 'Abhi koi bid qabool nahi hui'),
  nothingHere: l('Nothing here', 'Yahan kuch nahi'),

  // Saved jobs
  savedMeta: l('Jobs you’ve kept to come back to', 'Baad ke liye rakhe hue kaam'),
  noSaved: l('No saved jobs', 'Koi mehfooz kaam nahi'),
  noSavedBody: l(
    'Tap the bookmark on a job in your feed to keep it here',
    'Kaam ke saath bane nishan ko dabayein, woh yahan aa jayega',
  ),
  notOpen: l('No longer open', 'Band ho gaya'),

  // Bookings
  scheduled: l('Scheduled', 'Tay ho gaya'),
  inProgress: l('In progress', 'Kaam jaari'),
  toConfirm: l('To confirm', 'Tasdeeq baqi'),
  completed: l('Completed', 'Mukammal'),
  cancelled: l('Cancelled', 'Cancel'),
  noBookings: l('No bookings yet', 'Abhi koi booking nahi'),
  noBookingsBody: l(
    'When a customer accepts your bid, the booking shows up here',
    'Jab customer aap ki bid qabool karega, booking yahan aayegi',
  ),
  stepBooked: l('Booked', 'Tay'),
  stepStarted: l('Started', 'Shuru'),
  stepDone: l('Done', 'Mukammal'),
  agreedPrice: l('Agreed price', 'Tay shuda rate'),
  startJob: l('Start job', 'Kaam shuru'),
  markDone: l('Mark as done', 'Ho gaya'),
  markDoneTitle: l('Mark this job as done?', 'Kya kaam mukammal ho gaya?'),
  markDoneBody: l(
    'The customer will be asked to confirm. You can’t cancel the booking after this',
    'Customer se tasdeeq li jayegi. Is ke baad booking cancel nahi ho sakti',
  ),
  waitingForCustomer: l('Waiting for the customer to confirm', 'Customer ki tasdeeq ka intezaar hai'),
  completesBy: l('If they don’t answer, it completes on', 'Jawab na mile to khud mukammal ho jayega'),
  sentBack: l('The customer says it isn’t finished', 'Customer ke mutabiq kaam abhi baqi hai'),
  reportProblem: l('Report a problem', 'Masla batayein'),
  cancelBooking: l('Cancel booking', 'Cancel karein'),
  cancelBookingTitle: l('Cancel this booking?', 'Kya aap booking cancel kar rahe hain?'),
  keepIt: l('Keep it', 'Rehne dein'),
  tellThemWhy: l('Tell them why', 'Customer ko wajah batayein'),
  errReason: l('Say why you are cancelling', 'Cancel karne ki wajah likhein'),
  toastStarted: l('Job started', 'Kaam shuru ho gaya'),
  toastDone: l('Sent to the customer to confirm', 'Customer ko tasdeeq ke liye bhej diya'),
  toastCancelled: l('Booking cancelled', 'Booking cancel ho gayi'),

  // Profile
  addTradeFirst: l('Add a trade to start getting jobs', 'Kaam lene ke liye apna hunar chunein'),
  availability: l('Availability', 'Kya aap kaam ke liye farigh hain?'),
  available: l('Available', 'Farigh'),
  busy: l('Busy', 'Masroof'),
  offlineShort: l('Offline', 'Kaam band'),
  offlineHint: l(
    'Customers can’t send you direct requests while offline',
    'Offline hon to customer aap ko request nahi bhej sakte',
  ),
  trades: l('Trades', 'Aap ke hunar'),
  hourlyRate: l('Hourly rate', 'Ek ghantay ka rate'),
  saveTrades: l('Save trades', 'Hunar save karein'),
  errRate: l('Enter a rate', 'Rate likhein'),
  about: l('About', 'Aap ke baare mein'),
  experience: l('Years of experience', 'Kitne saal ka tajurba'),
  aboutYou: l('About you', 'Apne baare mein likhein'),
  aboutHint: l('What you do best, tools you bring', 'Aap kya acha karte hain, kaunse auzaar hain'),
  save: l('Save', 'Save karein'),
  toastTrades: l('Trades saved', 'Hunar save ho gaye'),
  toastProfile: l('Profile saved', 'Profile save ho gayi'),
} as const satisfies Record<string, Label>

/** Both languages as one line of text: "Send bid · Bid bhejein". */
export const both = (label: Label) => `${label.en} · ${label.ur}`
