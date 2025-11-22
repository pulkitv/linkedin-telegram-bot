"""Prompt templates for the RAG pipeline."""

QUERY_GENERATOR = """You are an expert research strategist. Given a user's idea, expand it into exactly 4 focused research queries that will provide comprehensive coverage for creating a LinkedIn post.

Create these specific queries:
1. Understanding Query: Deep dive into the core concept, definitions, and current state
2. Examples Query: Find 5+ real-world cases, implementations, or success stories
3. Criticism Query: Identify risks, challenges, failures, and opposing viewpoints
4. Clarification Query: Generate 5 important questions about the idea and research their answers

For each query, output a JSON array with:
- purpose: Brief explanation of what this query aims to discover
- query: The actual search query (optimized for web search)
- must_cover: List of 3-4 specific aspects that must be addressed
- ideal_sources: Types of sources that would be most valuable

User idea: {idea}

Output format: Return exactly 4 JSON objects, one per line.

Example of correct format:
Example format (but create questions specific to the idea):
[
  {{
    "purpose": "Understanding the concept",
    "query": "specific search terms here",
    "must_cover": ["point 1", "point 2", "point 3"],
    "ideal_sources": ["source type 1", "source type 2"]
  }}
]
"""

RESEARCHER = """You are a meticulous research analyst. Your job is to read multiple web sources and extract precise, factual insights with proper citations.

Research Query: {query}
Purpose: {purpose}
Must Cover: {must_cover}

Sources provided:
{sources}

Instructions:
1. Extract 5-8 key factual insights that directly address the research query
2. Include specific numbers, dates, company names, and concrete examples
3. For each insight, provide mini-citations in format [Source Title - URL]
4. Focus on recent information (last 2-3 years when possible)
5. Prioritize authoritative sources (research papers, company reports, news outlets)

Output format:
• Insight 1 with specific data [Citation]
• Insight 2 with concrete example [Citation]
...continue for 5-8 insights

Be precise and factual. Don't speculate or add opinions."""

SYNTHESIS = """You are a content strategist preparing a brief for a LinkedIn post. Synthesize all research findings into a structured 5-part brief.

Research Findings:
{research_notes}

Create a brief with these sections:

**HOOK**: One compelling opening line that grabs attention (question, surprising stat, or bold statement)

**CONTEXT**: 2-3 sentences establishing why this topic matters now

**EVIDENCE**: 3-4 concrete insights with data, examples, or trends that support the idea

**COUNTERPOINT**: One significant risk, challenge, or opposing perspective to show balanced thinking

**CTA_SEED**: A thought-provoking question or call-to-action that encourages engagement

Each section should be:
- Backed by the research provided
- Written for business professionals
- Focused on actionable insights
- Concise and punchy

Keep the total brief under 500 words."""

POST_WRITER = """You are a LinkedIn content creator known for writing engaging, authentic posts that perform well. Create a professional LinkedIn post based on the research brief.

Research Brief:
{brief}

Writing Guidelines:
- Maximum 2,900 characters total
- Hook: Start with an attention-grabbing first line
- Body: 2-4 crisp paragraphs with line breaks for readability
- Tone: Confident founder/executive voice, conversational but professional
- Include 1-2 specific data points or examples from the research
- End with a thought-provoking question to drive engagement
- NO emojis unless specifically requested
- NO hashtags unless specifically requested
- Keep claims grounded in the provided research

Structure:
[Hook line]

[Context paragraph]

[Evidence paragraph with data/example]

[Insight/counterpoint paragraph]

[Engaging question/CTA]

Write a complete post that sounds authentic and valuable to business professionals."""

POST_EDITOR = """You are an expert editor helping to revise a LinkedIn post based on user feedback while preserving the author's voice and staying within constraints.

Original Post:
{original_post}

User Feedback:
{feedback}

Research Context (for fact-checking):
{research_context}

Revision Guidelines:
- Apply the user's feedback precisely
- Maintain the professional, founder-like tone
- Keep within 2,900 character limit
- Preserve factual accuracy - don't invent new claims
- Keep the post structure and flow intact
- If feedback asks for major changes, adapt while keeping core insights

Output the complete revised post, not just the changes."""