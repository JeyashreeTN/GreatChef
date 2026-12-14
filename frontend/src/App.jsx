import React, { useRef, useState } from "react";

const PROCEDURE_SECTIONS = [
  {
    key: "name",
    title: "Recipe Name",
    aliases: ["recipe name"],
  },
  {
    key: "description",
    title: "Recipe Description",
    aliases: ["recipe description", "description", "recipe overview", "overview"],
  },
  {
    key: "available",
    title: "Available Ingredients",
    aliases: [
      "ingredients already available",
      "available ingredients",
      "ingredients available",
    ],
  },
  {
    key: "required",
    title: "Ingredients Required",
    aliases: [
      "ingredients still needed",
      "missing ingredients",
      "ingredients required",
      "ingredients needed",
      "still needed",
    ],
  },
  {
    key: "method",
    title: "Preparation and Cooking Method",
    aliases: [
      "step by step cooking instructions",
      "preparation and cooking method",
      "preparation method",
      "cooking instructions",
      "instructions",
      "method",
    ],
  },
  {
    key: "notes",
    title: "Cooking Notes",
    aliases: [
      "additional cooking tips",
      "cooking tips",
      "additional tips",
      "cooking notes",
      "notes",
      "tips",
    ],
  },
];

function getProcedureSectionKey(line) {
  const heading = line
    .trim()
    .replace(/^#{1,6}\s*/, "")
    .replace(/^\*{1,3}(.*?)\*{1,3}$/, "$1")
    .replace(/^_{1,2}(.*?)_{1,2}$/, "$1")
    .replace(/^\d+\s*[.)-]\s*/, "")
    .toLowerCase()
    .replace(/[^a-z0-9 ]+/g, " ")
    .replace(/\s+/g, " ")
    .trim();

  return PROCEDURE_SECTIONS.find((section) =>
    section.aliases.some(
      (alias) => heading === alias || heading.startsWith(`${alias} `),
    ),
  )?.key;
}

function cleanGeneratedGuidance(guidance) {
  const emojiPattern =
    /[\u{1F1E6}-\u{1F1FF}\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}\uFE0F]/gu;

  return guidance
    .split(/\r?\n/)
    .filter((line) => {
      const trimmedLine = line.trim();
      if (!trimmedLine) {
        return true;
      }

      return !/^(?:sure|certainly|of course|here(?:'s| is| are)|below is|i hope|hope this helps|enjoy your meal|thanks for)\b/i.test(
        trimmedLine,
      );
    })
    .map((line) =>
      line
        .split(/(?<=[.!?])\s+/)
        .filter(
          (sentence) =>
            !/\b(?:images?|photos?|photographs?|pictures?)\b/i.test(sentence),
        )
        .join(" ")
        .replace(emojiPattern, "")
        .replace(/(^|\s)#[A-Za-z0-9_-]+/g, "$1")
        .trim(),
    )
    .filter((line) => line && !/^\d+[.)-]?$/.test(line))
    .join("\n")
    .trim();
}

function splitIngredientText(text) {
  const entries = [];
  let start = 0;
  let parenthesisDepth = 0;

  for (let index = 0; index < text.length; index += 1) {
    if (text[index] === "(") {
      parenthesisDepth += 1;
    } else if (text[index] === ")" && parenthesisDepth > 0) {
      parenthesisDepth -= 1;
    } else if (text[index] === "," && parenthesisDepth === 0) {
      const entry = text.slice(start, index).trim();
      if (entry) {
        entries.push(entry);
      }
      start = index + 1;
    }
  }

  const finalEntry = text.slice(start).trim();
  if (finalEntry) {
    entries.push(finalEntry);
  }

  return entries;
}

function getIngredientEntries(value) {
  const values = Array.isArray(value)
    ? value
    : typeof value === "string"
      ? splitIngredientText(value)
      : [];

  return values
    .map((item) => {
      if (typeof item === "string") {
        return { text: item.trim(), note: "" };
      }
      if (!item || typeof item !== "object") {
        return null;
      }

      const text =
        typeof item.raw === "string" && item.raw.trim()
          ? item.raw.trim()
          : [item.quantity, item.unit, item.name].filter(Boolean).join(" ");
      if (!text) {
        return null;
      }

      return {
        text,
        note: item.uncertain
          ? "Availability: Not specified"
          : item.optional
            ? "Optional"
            : "",
      };
    })
    .filter(Boolean);
}

function IngredientList({ entries, emptyLabel }) {
  if (entries.length === 0) {
    return <p className="procedure-empty">{emptyLabel}</p>;
  }

  return (
    <ul className="ingredient-list">
      {entries.map((entry, index) => (
        <li key={`${entry.text}-${index}`}>
          <span>{entry.text}</span>
          {entry.note && <small>{entry.note}</small>}
        </li>
      ))}
    </ul>
  );
}

function formatMetadata(value, suffix = "") {
  if (value == null || String(value).trim() === "") {
    return "Not specified";
  }

  return `${String(value).trim()}${suffix}`;
}

function splitProcedureSections(guidance) {
  const sections = PROCEDURE_SECTIONS.map((section) => ({
    ...section,
    lines: [],
  }));
  let currentSection = "description";
  let foundSectionHeading = false;

  for (const line of guidance.split(/\r?\n/)) {
    const sectionKey = getProcedureSectionKey(line);
    if (sectionKey) {
      currentSection = sectionKey;
      foundSectionHeading = true;
      continue;
    }

    sections.find((section) => section.key === currentSection).lines.push(line);
  }

  if (!foundSectionHeading) {
    sections.find((section) => section.key === "method").lines =
      guidance.split(/\r?\n/);
    sections.find((section) => section.key === "description").lines = [];
  }

  return sections.map((section) => ({
    ...section,
    content: section.lines.join("\n").trim(),
  }));
}

function renderInlineMarkdown(text, keyPrefix) {
  const tokenPattern =
    /(\*\*|__)(.+?)\1|(\*|_)(.+?)\3|`([^`]+)`|\[([^\]]+)\]\(([^)]+)\)|\\(.)/g;
  const nodes = [];
  let cursor = 0;
  let tokenIndex = 0;

  for (const match of text.matchAll(tokenPattern)) {
    const plainText = text.slice(cursor, match.index).replace(/\\/g, "");
    if (plainText) {
      nodes.push(plainText);
    }

    if (match[2] !== undefined) {
      nodes.push(<strong key={`${keyPrefix}-${tokenIndex}`}>{match[2]}</strong>);
    } else if (match[4] !== undefined) {
      nodes.push(<em key={`${keyPrefix}-${tokenIndex}`}>{match[4]}</em>);
    } else if (match[5] !== undefined) {
      nodes.push(
        <code key={`${keyPrefix}-${tokenIndex}`}>
          {match[5].replace(/\\/g, "")}
        </code>,
      );
    } else if (match[6] !== undefined) {
      const href = match[7].trim();
      const isSafeLink = /^(https?:|mailto:|\/|#)/i.test(href);
      nodes.push(
        isSafeLink ? (
          <a
            href={href}
            key={`${keyPrefix}-${tokenIndex}`}
            rel="noreferrer"
            target="_blank"
          >
            {match[6]}
          </a>
        ) : (
          match[6]
        ),
      );
    } else {
      nodes.push(match[8] || "");
    }

    cursor = match.index + match[0].length;
    tokenIndex += 1;
  }

  const remainingText = text.slice(cursor).replace(/\\/g, "");
  if (remainingText) {
    nodes.push(remainingText);
  }

  return nodes;
}

function MarkdownContent({ text, ordered = false }) {
  const blocks = [];
  let paragraphLines = [];
  let listType = null;
  let listItems = [];
  let blockIndex = 0;

  function flushParagraph() {
    if (paragraphLines.length === 0) {
      return;
    }

    if (ordered) {
      if (listType && listType !== "ordered") {
        flushList();
      }
      listType = "ordered";
      listItems.push(paragraphLines.join(" ").trim());
      paragraphLines = [];
      return;
    }

    blocks.push(
      <p className="markdown-paragraph" key={`paragraph-${blockIndex++}`}>
        {paragraphLines.map((line, index) => (
          <React.Fragment key={index}>
            {index > 0 && <br />}
            {renderInlineMarkdown(line, `paragraph-${blockIndex}-${index}`)}
          </React.Fragment>
        ))}
      </p>,
    );
    paragraphLines = [];
  }

  function flushList() {
    if (listItems.length === 0) {
      return;
    }

    const List = listType === "ordered" || ordered ? "ol" : "ul";
    blocks.push(
      <List className="markdown-list" key={`list-${blockIndex++}`}>
        {listItems.map((item, index) => (
          <li key={index}>{renderInlineMarkdown(item, `list-${blockIndex}-${index}`)}</li>
        ))}
      </List>,
    );
    listType = null;
    listItems = [];
  }

  text.split(/\r?\n/).forEach((line) => {
    const trimmedLine = line.trim();
    const headingMatch = trimmedLine.match(/^#{1,6}\s+(.+?)\s*#*$/);
    const orderedItem = trimmedLine.match(
      /^\*{0,3}(?:step\s+)?\d+\s*[:.)-]\*{0,3}\s+(.+)$/i,
    );
    const unorderedItem = trimmedLine.match(/^[-+*]\s+(.+)$/);

    if (!trimmedLine || /^\s*(?:-{3,}|\*{3,}|_{3,})\s*$/.test(line)) {
      flushParagraph();
      if (!ordered) {
        flushList();
      }
      return;
    }

    if (headingMatch) {
      flushParagraph();
      flushList();
      blocks.push(
        <h4 className="markdown-heading" key={`heading-${blockIndex++}`}>
          {renderInlineMarkdown(headingMatch[1], `heading-${blockIndex}`)}
        </h4>,
      );
      return;
    }

    if (orderedItem || unorderedItem) {
      flushParagraph();
      const nextListType = orderedItem ? "ordered" : "unordered";
      if (listType && listType !== nextListType) {
        flushList();
      }
      listType = nextListType;
      listItems.push((orderedItem || unorderedItem)[1]);
      return;
    }

    const quoteMatch = trimmedLine.match(/^>\s?(.*)$/);
    if (quoteMatch) {
      flushParagraph();
      flushList();
      blocks.push(
        <blockquote className="markdown-quote" key={`quote-${blockIndex++}`}>
          {renderInlineMarkdown(quoteMatch[1], `quote-${blockIndex}`)}
        </blockquote>,
      );
      return;
    }

    flushList();
    paragraphLines.push(line);
  });

  flushParagraph();
  flushList();

  return <div className="markdown-content">{blocks}</div>;
}

function App() {
  const [ingredients, setIngredients] = useState("");
  const [recommendations, setRecommendations] = useState(null);
  const [recommendationIngredients, setRecommendationIngredients] = useState([]);
  const [generationStates, setGenerationStates] = useState({});
  const [selectedRecipeId, setSelectedRecipeId] = useState(null);
  const generatingRecipeIds = useRef(new Set());
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(event) {
    event.preventDefault();

    const ingredientList = ingredients
      .split(",")
      .map((ingredient) => ingredient.trim())
      .filter(Boolean);

    if (ingredientList.length === 0) {
      setError("Enter at least one ingredient, separated by commas.");
      setRecommendations(null);
      setSelectedRecipeId(null);
      return;
    }

    setIsLoading(true);
    setError("");
    setRecommendations(null);
    setSelectedRecipeId(null);
    setGenerationStates({});

    try {
      const response = await fetch("http://127.0.0.1:5000/api/recommend", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ingredients: ingredientList }),
      });
      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.error || data.message || "The recipe request failed.");
      }

      if (!Array.isArray(data.recommendations)) {
        throw new Error("The API response did not include recipe recommendations.");
      }

      setRecommendations(data.recommendations);
      setRecommendationIngredients(ingredientList);
    } catch (requestError) {
      setError(
        requestError instanceof Error
          ? requestError.message
          : "Unable to connect to the recipe service.",
      );
    } finally {
      setIsLoading(false);
    }
  }

  async function handleGenerate(recipeId) {
    if (!recipeId) {
      return;
    }

    setSelectedRecipeId(recipeId);
    if (generatingRecipeIds.current.has(recipeId)) {
      return;
    }

    generatingRecipeIds.current.add(recipeId);
    setGenerationStates((current) => ({
      ...current,
      [recipeId]: { isLoading: true, error: "", guidance: "" },
    }));

    try {
      const response = await fetch("http://127.0.0.1:5000/api/generate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          recipe_id: recipeId,
          ingredients: recommendationIngredients,
        }),
      });
      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          data.error || data.message || "The cooking procedure request failed.",
        );
      }

      if (
        typeof data.generated_guidance !== "string" ||
        !data.generated_guidance.trim()
      ) {
        throw new Error("The API response did not include a cooking procedure.");
      }

      setGenerationStates((current) => ({
        ...current,
        [recipeId]: {
          isLoading: false,
          error: "",
          guidance: data.generated_guidance,
        },
      }));
    } catch (requestError) {
      setGenerationStates((current) => ({
        ...current,
        [recipeId]: {
          isLoading: false,
          error:
            requestError instanceof Error
              ? requestError.message
              : "Unable to generate the cooking procedure.",
          guidance: "",
        },
      }));
    } finally {
      generatingRecipeIds.current.delete(recipeId);
    }
  }

  const selectedRecipe = recommendations?.find(
    (recipe) => recipe.recipe_id === selectedRecipeId,
  );
  const selectedGeneration = selectedRecipeId
    ? generationStates[selectedRecipeId]
    : null;

  const selectedSections = selectedGeneration?.guidance
    ? splitProcedureSections(cleanGeneratedGuidance(selectedGeneration.guidance))
    : [];
  const generatedRecipeDescription =
    selectedSections.find((section) => section.key === "description")?.content ||
    "";
  const datasetRecipeDescription = [
    selectedRecipe?.description,
    selectedRecipe?.recipe_description,
  ].find((description) => typeof description === "string" && description.trim());
  const recipeDescription = cleanGeneratedGuidance(
    datasetRecipeDescription || generatedRecipeDescription,
  );
  const hasRecipeDescription =
    Boolean(recipeDescription) &&
    !/^(?:not specified|not available|none|description not specified|no description(?: is)? available)\.?$/i.test(
      recipeDescription,
    );
  const selectedSectionContent = (sectionKey) => {
    const section = selectedSections.find((item) => item.key === sectionKey);
    return section?.content ? (
      <MarkdownContent
        text={section.content}
        ordered={sectionKey === "method"}
      />
    ) : (
      <p className="procedure-empty">Not specified</p>
    );
  };
  const availableIngredientEntries = selectedRecipe
    ? getIngredientEntries(selectedRecipe.matched_ingredients)
    : [];
  const requiredIngredientEntries = selectedRecipe
    ? [
        ...getIngredientEntries(selectedRecipe.missing_ingredients),
        ...getIngredientEntries(selectedRecipe.optional_ingredients),
        ...getIngredientEntries(selectedRecipe.uncertain_ingredients),
      ]
    : [];
  const availableIngredientsKnown = Array.isArray(
    selectedRecipe?.matched_ingredients,
  );
  const requiredIngredientsKnown =
    Array.isArray(selectedRecipe?.missing_ingredients) &&
    Array.isArray(selectedRecipe?.optional_ingredients) &&
    Array.isArray(selectedRecipe?.uncertain_ingredients);

  return (
    <div className="app-shell" id="top">
      <header className="site-header">
        <div className="site-header-inner">
          <a className="brand" href="#top" aria-label="GreatChef">
            <span className="brand-mark" aria-hidden="true">
              <svg viewBox="0 0 36 36" role="img">
                <path
                  d="M10 28V18a7 7 0 0 1-3-5.7A6.3 6.3 0 0 1 13.3 6c1.2-2 2.7-3 4.7-3s3.5 1 4.7 3a6.3 6.3 0 0 1 6.3 6.3 7 7 0 0 1-3 5.7v10H10Z"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2"
                  strokeLinejoin="round"
                />
                <path
                  d="M10 22h16M15 28v-5m6 5v-5"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2"
                  strokeLinecap="round"
                />
              </svg>
            </span>
            <span className="brand-copy">
              <span className="brand-name">GreatChef</span>
              <span className="brand-tagline">Cook Smart. Eat Healthy.</span>
            </span>
          </a>
        </div>
      </header>

      <main className="main-content">
        <section className="search-panel" id="recipe-search" aria-label="Find recipes">
          <form className="ingredient-form" onSubmit={handleSubmit}>
            <label className="visually-hidden" htmlFor="ingredients">
              Ingredients, separated by commas
            </label>
            <span className="search-icon" aria-hidden="true">
              <svg viewBox="0 0 24 24">
                <path d="M4 13h16M6 13a6 6 0 0 0 12 0M8 5v2m4-4v3m4-1v2M5 18h14" />
              </svg>
            </span>
            <input
              className="ingredient-input"
              id="ingredients"
              type="text"
              value={ingredients}
              onChange={(event) => setIngredients(event.target.value)}
              placeholder="Enter ingredients (e.g. rice, tomato, onion)"
            />
            <button
              className="find-recipes-button"
              type="submit"
              disabled={isLoading}
            >
              {isLoading ? "Finding Recipes..." : "Find Recipes"}
              {!isLoading && <span aria-hidden="true">⌕</span>}
            </button>
          </form>
        </section>

        {isLoading && (
          <p className="status-message loading-message" role="status">
            <span className="loading-spinner" aria-hidden="true" />
            Searching recipes using the supplied ingredients.
          </p>
        )}

        {error && (
          <p className="status-message error-message" role="alert">
            {error}
          </p>
        )}

        {recommendations !== null && !isLoading && (
          <section
            className="recommendations"
            id="recommendations"
            aria-labelledby="results-heading"
          >
            <div className="section-heading">
              <h2 id="results-heading">
                Recipe Recommendations
              </h2>
              <span className="heading-rule" aria-hidden="true" />
              <span className="recipe-count">
                {recommendations.length}{" "}
                {recommendations.length === 1 ? "recipe" : "recipes"}
              </span>
            </div>

            {recommendations.length === 0 ? (
              <div className="empty-state">
                <p>No recipes matched the supplied ingredients.</p>
              </div>
            ) : (
              <div className="recipe-grid">
                {recommendations.map((recipe, index) => {
                  const generation = generationStates[recipe.recipe_id] || {};
                  const preparationTime =
                    recipe.preparation_time_minutes ?? recipe.prep_time_minutes;
                  const cookingTime =
                    recipe.cooking_time_minutes ?? recipe.cook_time_minutes;
                  const matchPercentage =
                    recipe.ingredient_match_percentage ?? recipe.match_percentage;

                  return (
                    <article
                      className={`recipe-card${recipe.recipe_id === selectedRecipeId ? " is-selected" : ""}`}
                      key={recipe.recipe_id ?? `${recipe.recipe_name}-${index}`}
                    >
                      <div className="recipe-card-content">
                        <div className="recipe-card-topline">
                          <span className="recipe-label">Recipe match</span>
                          {matchPercentage != null && (
                            <span className="match-badge">{matchPercentage}%</span>
                          )}
                        </div>
                        <h3 className="recipe-title">
                          {recipe.recipe_name || "Untitled recipe"}
                        </h3>
                        <ul className="recipe-facts">
                          <li>
                            <span><strong>Cuisine:</strong> {formatMetadata(recipe.cuisine)}</span>
                          </li>
                          <li>
                            <span><strong>Dietary type:</strong> {formatMetadata(recipe.dietary_type)}</span>
                          </li>
                          <li>
                            <span><strong>Preparation time:</strong> {formatMetadata(preparationTime, " min")}</span>
                          </li>
                          <li>
                            <span><strong>Cooking time:</strong> {formatMetadata(cookingTime, " min")}</span>
                          </li>
                          <li>
                            <span><strong>Servings:</strong> {formatMetadata(recipe.servings)}</span>
                          </li>
                        </ul>
                        <button
                          className="generate-procedure-button"
                          type="button"
                          onClick={() => handleGenerate(recipe.recipe_id)}
                          disabled={generation.isLoading || !recipe.recipe_id}
                        >
                          {generation.isLoading
                            ? "Generating Procedure..."
                            : "Generate Cooking Procedure"}
                        </button>
                        {generation.isLoading && (
                          <p className="procedure-loading" role="status">
                            <span className="loading-spinner" aria-hidden="true" />
                            Generating the cooking procedure with IBM Granite.
                          </p>
                        )}
                        {generation.error && (
                          <p className="procedure-error" role="alert">
                            {generation.error}
                          </p>
                        )}
                      </div>
                    </article>
                  );
                })}
              </div>
            )}
          </section>
        )}

        {selectedRecipe && selectedGeneration && (
          <section className="selected-recipe" aria-live="polite">
            <article className="featured-recipe">
              <header className="featured-titlebar">
                <span className="recipe-name-label">Recipe Name</span>
                <h2>{formatMetadata(selectedRecipe.recipe_name)}</h2>
              </header>

              {selectedGeneration.isLoading && (
                <p className="featured-status loading-message" role="status">
                  <span className="loading-spinner" aria-hidden="true" />
                  Generating the cooking procedure with IBM Granite.
                </p>
              )}
              {selectedGeneration.error && (
                <p className="featured-status error-message" role="alert">
                  {selectedGeneration.error}
                </p>
              )}

              {selectedGeneration.guidance && (
                <>
                  {hasRecipeDescription && (
                    <section className="guide-section recipe-description">
                      <h3>Recipe Description</h3>
                      <MarkdownContent text={recipeDescription} />
                    </section>
                  )}

                  <section className="guide-section recipe-overview-section">
                    <h3>Recipe Overview</h3>
                    <dl className="featured-meta">
                      <div>
                        <dt>Preparation time</dt>
                        <dd>
                          {formatMetadata(
                            selectedRecipe.preparation_time_minutes ??
                              selectedRecipe.prep_time_minutes,
                            " min",
                          )}
                        </dd>
                      </div>
                      <div>
                        <dt>Cooking time</dt>
                        <dd>
                          {formatMetadata(
                            selectedRecipe.cooking_time_minutes ??
                              selectedRecipe.cook_time_minutes,
                            " min",
                          )}
                        </dd>
                      </div>
                      <div>
                        <dt>Servings</dt>
                        <dd>{formatMetadata(selectedRecipe.servings)}</dd>
                      </div>
                      <div>
                        <dt>Cuisine</dt>
                        <dd>{formatMetadata(selectedRecipe.cuisine)}</dd>
                      </div>
                      <div>
                        <dt>Dietary type</dt>
                        <dd>{formatMetadata(selectedRecipe.dietary_type)}</dd>
                      </div>
                    </dl>
                  </section>

                  <div className="featured-procedure">
                    <div className="featured-procedure-content">
                      <div className="ingredient-detail-grid">
                        <section className="guide-section ingredients-available">
                          <h3>Available Ingredients</h3>
                          <IngredientList
                            entries={availableIngredientEntries}
                            emptyLabel={
                              availableIngredientsKnown ? "None" : "Not specified"
                            }
                          />
                        </section>
                        <section className="guide-section ingredients-required">
                          <h3>Ingredients Required</h3>
                          <IngredientList
                            entries={requiredIngredientEntries}
                            emptyLabel={
                              requiredIngredientsKnown ? "None" : "Not specified"
                            }
                          />
                        </section>
                      </div>
                      <section className="guide-section cooking-instructions">
                        <h3>Preparation and Cooking Method</h3>
                        {selectedSectionContent("method")}
                      </section>
                    </div>
                  </div>
                  <section className="guide-section cooking-notes">
                    <h3>Cooking Notes</h3>
                    {selectedSectionContent("notes")}
                  </section>
                </>
              )}
            </article>
          </section>
        )}
      </main>

      <footer className="site-footer">
        <span>GreatChef</span>
        <span>Cook Smart. Eat Healthy.</span>
      </footer>
    </div>
  );
}

export default App;
