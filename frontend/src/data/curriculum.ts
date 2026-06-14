// Single source of truth for the EchoMind curriculum.
// Concept IDs are preserved exactly so the backend / API contract is unchanged.
// Display labels, standards, and descriptions match the product mockups.

export type Domain = 'math' | 'language' | 'approaches'

export interface ConceptDef {
  id: string
  label: string
  standard: string
  description: string
  prereqs: string[]
}

export interface DomainDef {
  id: Domain
  title: string
  /** Short badge text shown in the circular domain badge. */
  badge: string
  /** Spoken-name of the domain used in breadcrumbs and headers. */
  shortName: string
  concepts: ConceptDef[]
}

export const DOMAINS: DomainDef[] = [
  {
    id: 'math',
    title: 'Mathematics',
    badge: '123',
    shortName: 'Mathematics',
    concepts: [
      {
        id: 'fractions_equivalence',
        label: 'Fractions — Numerator & Denominator',
        standard: 'Common Core: Number & Operations — Fractions',
        description:
          'Students learn to identify the numerator (top number) and denominator (bottom number) of a fraction, understand what each represents, and connect fractions to real-world part-whole relationships.',
        prereqs: [],
      },
      {
        id: 'decimal_place_value',
        label: 'Equivalent Fractions',
        standard: 'Common Core: 4.NF.A.1',
        description:
          'Students recognize and generate equivalent fractions, using visual models and multiplication to show that fractions like 1/2 and 2/4 name the same amount.',
        prereqs: ['fractions_equivalence'],
      },
      {
        id: 'multi_digit_operations',
        label: 'Comparing Fractions',
        standard: 'Common Core: 4.NF.A.2',
        description:
          'Students compare two fractions with different numerators and denominators by creating common denominators or reasoning about benchmark fractions.',
        prereqs: ['fractions_equivalence'],
      },
      {
        id: 'geometry_2d_shapes',
        label: 'Multi-Digit Multiplication',
        standard: 'Common Core: 4.NBT.B.5',
        description:
          'Students multiply multi-digit whole numbers using place value, area models, and the standard algorithm.',
        prereqs: ['decimal_place_value'],
      },
      {
        id: 'data_and_measurement',
        label: 'Long Division',
        standard: 'Common Core: 4.NBT.B.6',
        description:
          'Students find whole-number quotients and remainders using place value, the relationship between multiplication and division, and area models.',
        prereqs: ['geometry_2d_shapes'],
      },
      {
        id: 'expressions_and_patterns',
        label: 'Area & Perimeter',
        standard: 'Common Core: 4.MD.A.3',
        description:
          'Students apply area and perimeter formulas for rectangles to solve real-world and mathematical problems.',
        prereqs: ['data_and_measurement'],
      },
    ],
  },
  {
    id: 'language',
    title: 'Language Arts',
    badge: 'ELA',
    shortName: 'Language Arts',
    concepts: [
      {
        id: 'main_idea_and_details',
        label: 'Main Idea & Key Details',
        standard: 'Common Core: RI.4.2',
        description:
          'Students determine the main idea of an informational text and explain how it is supported by key details.',
        prereqs: [],
      },
      {
        id: 'vocabulary_context_clues',
        label: 'Context Clues',
        standard: 'Common Core: RI.4.4',
        description:
          'Students use context clues within a sentence or paragraph to figure out the meaning of unfamiliar words and phrases.',
        prereqs: ['main_idea_and_details'],
      },
      {
        id: 'text_evidence',
        label: 'Parts of Speech',
        standard: 'Common Core: L.4.1',
        description:
          'Students identify and use nouns, verbs, adjectives, and adverbs correctly in their own sentences.',
        prereqs: ['vocabulary_context_clues'],
      },
      {
        id: 'figurative_language',
        label: 'Figurative Language',
        standard: 'Common Core: RL.4.4',
        description:
          'Students identify and interpret similes, metaphors, idioms, and other figurative expressions in texts.',
        prereqs: ['text_evidence'],
      },
      {
        id: 'text_structure',
        label: "Author's Point of View",
        standard: 'Common Core: RI.4.6',
        description:
          'Students compare a firsthand and secondhand account of an event and describe the differences in focus and information.',
        prereqs: ['figurative_language'],
      },
      {
        id: 'opinion_writing',
        label: 'Text Structure & Features',
        standard: 'Common Core: RI.4.5',
        description:
          'Students describe the overall structure of a text and use text features such as headings and captions to locate information.',
        prereqs: ['text_structure'],
      },
    ],
  },
  {
    id: 'approaches',
    title: 'Science & Inquiry',
    badge: 'SCI',
    shortName: 'Science & Inquiry',
    concepts: [
      {
        id: 'matter_and_properties',
        label: 'The Water Cycle',
        standard: 'NGSS: 5-ESS2-1',
        description:
          'Students model how water moves through evaporation, condensation, precipitation, and collection in the water cycle.',
        prereqs: [],
      },
      {
        id: 'ecosystems_food_webs',
        label: 'Ecosystems & Food Chains',
        standard: 'NGSS: 5-LS2-1',
        description:
          'Students model the movement of matter and energy among producers, consumers, and decomposers in an ecosystem.',
        prereqs: ['matter_and_properties'],
      },
      {
        id: 'force_and_motion',
        label: 'States of Matter',
        standard: 'NGSS: 5-PS1-1',
        description:
          'Students investigate the properties of solids, liquids, and gases and how matter changes state.',
        prereqs: ['ecosystems_food_webs'],
      },
      {
        id: 'earth_systems',
        label: 'Forces & Motion',
        standard: 'NGSS: 3-PS2-1',
        description:
          'Students explore how balanced and unbalanced forces affect the motion of an object.',
        prereqs: ['force_and_motion'],
      },
      {
        id: 'energy_transfer',
        label: "Earth's Layers",
        standard: 'NGSS: 4-ESS2-1',
        description:
          "Students describe the crust, mantle, and core and how Earth's layers differ in composition.",
        prereqs: ['earth_systems'],
      },
      {
        id: 'life_cycles_and_traits',
        label: 'Plant & Animal Cells',
        standard: 'NGSS: 5-LS1-1',
        description:
          'Students compare the basic structures of plant and animal cells and the function of each part.',
        prereqs: ['energy_transfer'],
      },
    ],
  },
]

// Flat lookups derived from the single source above.
export const CONCEPT_BY_ID: Record<string, ConceptDef & { domain: Domain }> = {}
export const DOMAIN_BY_CONCEPT: Record<string, DomainDef> = {}
for (const d of DOMAINS) {
  for (const c of d.concepts) {
    CONCEPT_BY_ID[c.id] = { ...c, domain: d.id }
    DOMAIN_BY_CONCEPT[c.id] = d
  }
}

export type ConceptStatus = 'mastered' | 'available' | 'locked'

/** Derive a concept's status from the child's mastery map. */
export function conceptStatus(
  concept: ConceptDef,
  mastery: Record<string, string>
): ConceptStatus {
  if (mastery[concept.id] === 'mastered') return 'mastered'
  const ready = concept.prereqs.every((pid) => mastery[pid] === 'mastered')
  return ready ? 'available' : 'locked'
}
