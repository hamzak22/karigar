// The questions on the Help screen. Every answer describes how Karigar behaves now
// (backend/IMPLEMENTATION.md): update it here when a rule changes.

export type FaqGroup = 'hiring' | 'working' | 'account'

export interface Faq {
  q: string
  a: string
}

export const FAQ_GROUPS: { value: FaqGroup; label: string }[] = [
  { value: 'hiring', label: 'Hiring' },
  { value: 'working', label: 'Working' },
  { value: 'account', label: 'Account' },
]

export const FAQ: Record<FaqGroup, Faq[]> = {
  hiring: [
    {
      q: 'How do I hire someone?',
      a: 'Post a job with the trade, city and area. Workers in that city who do that trade send you a price and an arrival time. Compare them by price, arrival time or rating, then accept the one you want. That creates the booking.',
    },
    {
      q: 'Can I ask for a lower price?',
      a: 'Yes. Tap Ask for a lower price on a bid and enter what you want to pay. The worker can agree, send a price in between or keep theirs. You can ask up to 3 times on each bid, and nothing is booked until you accept. Tap Decline if you don’t want the bid at all; that worker can’t bid on the job again.',
    },
    {
      q: 'Can I ask one worker directly?',
      a: 'Yes. Open Find workers, pick a worker and tap Send a request. Only that worker sees it. They can send you a price or decline.',
    },
    {
      q: 'When do I get the worker’s phone number?',
      a: 'As soon as you accept a bid. Both of you then see each other’s number, and the worker sees your full address. Before that, workers only see the area.',
    },
    {
      q: 'Does Karigar check the workers?',
      a: 'No. Karigar does not check IDs or insure the work. Read the worker’s reviews before you accept, and have someone else with you while they are there.',
    },
    {
      q: 'How do I pay?',
      a: 'You pay the worker directly, at the price you accepted: a flat fee or an hourly rate. Karigar does not take payment in the app.',
    },
    {
      q: 'Can I cancel?',
      a: 'An open job can be cancelled from its page, and any bids on it are withdrawn. A booking can be cancelled by either side while it is scheduled or in progress; you will be asked for a short reason. Once the worker marks it as done, tap Not finished instead if there is work left.',
    },
    {
      q: 'What if the worker says it’s done but it isn’t?',
      a: 'Open the booking, tap Not finished and say what is left. It goes back to in progress and the worker is told. If you can’t agree, tap Report a problem on the booking. If you don’t answer within 48 hours, the booking completes by itself.',
    },
    {
      q: 'How do reviews work?',
      a: 'Once the booking is completed, you can rate them from 1 to 5 stars and add a comment. Each booking gets one review.',
    },
  ],
  working: [
    {
      q: 'How do I start getting jobs?',
      a: 'Turn on worker mode from your Account page, then add your trades and hourly rates on your Profile and set yourself as available. Open jobs in your city and trades then appear under Find work.',
    },
    {
      q: 'Why don’t I see some jobs?',
      a: 'Find work only shows open jobs in your home city and your trades, plus direct requests sent to you. Add trades on your Profile, or change your city on the Account page.',
    },
    {
      q: 'Can I change my bid?',
      a: 'You can send one bid per job, and you can’t edit it yourself. If the customer asks for a lower price, you can agree, send a price in between or keep yours under My bids. You can’t raise it again.',
    },
    {
      q: 'What happens when my bid is accepted?',
      a: 'You get a notification and the job moves to Bookings, where you will find the customer’s phone number and address. Tap Start job when you begin the work and Mark as done when it is finished. The customer then confirms it; if they don’t answer within 48 hours, it completes by itself.',
    },
    {
      q: 'Why can’t I change my city?',
      a: 'If you have a booking in your current city that is not completed yet, finish or cancel it first. One you marked as done counts until the customer confirms it. Your open bids in the old city are withdrawn when you move.',
    },
    {
      q: 'How is my rating worked out?',
      a: 'It is the average of all the stars customers have given you, shown to one decimal place.',
    },
  ],
  account: [
    {
      q: 'Can one account hire and work?',
      a: 'Yes. Every account can hire. Turn on worker mode to work as well, then use the Hire / Work switch at the top to move between the two.',
    },
    {
      q: 'Who can see my phone number?',
      a: 'Only the other person on a booking with you. It is never shown on your public profile or in search.',
    },
    {
      q: 'How do I delete my account?',
      a: 'Finish or cancel your active bookings, then tap Contact support and choose the topic My account. The team removes your name, phone number, e-mail and address. Finished bookings and reviews stay, shown as from “Deleted user”.',
    },
    {
      q: 'I reported a problem. When will I hear back?',
      a: 'You get a notification when the team starts on your request, replies or marks it resolved. Your requests and their replies are also listed on this page.',
    },
  ],
}
