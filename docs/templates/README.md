# Documentation Templates

This directory contains reusable templates for creating consistent documentation in Alphaseek.

## Available Templates

### [design.md](./design.md)
Template for design documents and technical specifications.

**Use when:**
- Proposing a new feature
- Documenting architectural decisions
- Planning technical implementation
- Writing design specifications

**Sections included:**
- Motivation and background
- Goals and non-goals
- Design overview
- Implementation details
- Testing strategy
- Alternatives considered

### [role_template.md](./role_template.md)
Template for creating Agent Team role specifications (SPEC.md files).

**Use when:**
- Creating a new team role
- Defining agent responsibilities and constraints
- Specifying which functions a role can/cannot use
- Setting up communication rules

**Sections included:**
- Frontmatter (name, description, skills, denied_functions)
- Core Identity
- Communication Rules (who can post comments)
- Deliverable Rule
- Constraints
- Anti-Patterns
## Using Templates

### 1. Copy the Template

```bash
# For a design document
cp docs/templates/design.md docs/design/MY_FEATURE.md
```

### 2. Fill in the Sections

- Replace placeholder text with your content
- Remove sections that don't apply
- Add additional sections as needed
- Keep the overall structure

### 3. Save in Appropriate Location

- Design docs → `docs/design/`
- Bug fixes → `docs/bugs/`
- General docs → Root directory

## Template Guidelines

### Good Template Usage

✅ **Do**:
- Follow the template structure
- Adapt to your specific needs
- Include code examples
- Add diagrams when helpful
- Keep it up-to-date

❌ **Don't**:
- Leave placeholder text in final doc
- Skip important sections without reason
- Copy-paste without customization
- Ignore the intended audience

### Customizing Templates

Feel free to:
- Add sections specific to your topic
- Rearrange sections for better flow
- Remove irrelevant sections
- Adjust detail level as appropriate

But maintain:
- Clear section headers
- Consistent formatting
- Professional tone
- Comprehensive coverage

## Creating New Templates

When creating a new template:

1. **Identify the Need**: What type of document is being created frequently?
2. **Extract Common Structure**: What sections appear in most examples?
3. **Create the Template**: Write a clear, reusable structure
4. **Add Guidelines**: Include usage notes and examples
5. **Update This README**: Document the new template

### Template Structure

```markdown
# Document Title

> Brief description of what this document covers

## Section 1
[Content or guidance]

## Section 2
[Content or guidance]

...

## Related Documents
- Link to related docs
```

## Examples

### Using design.md Template

```bash
# Create new provider design doc
cp docs/templates/design.md docs/design/ANTHROPIC_PROVIDER.md

# Edit the file
vim docs/design/ANTHROPIC_PROVIDER.md

# Fill in:
# - Motivation: Why add Anthropic provider?
# - Design: How will it work?
# - Implementation: Code structure
# - Testing: Test strategy
```

## Template Maintenance

### When to Update Templates

- New documentation patterns emerge
- Feedback suggests improvements
- Project standards change
- Missing sections identified

### How to Update Templates

1. Discuss proposed changes (open issue/PR)
2. Get feedback from maintainers
3. Update template file
4. Update this README
5. Notify in CHANGELOG

## Related Documentation

- **DOCS_ORGANIZATION.md**: Overall documentation structure
- **AGENTS.md**: AI agent guidance on documentation
- **docs/design/**: Design document examples

---

**Last Updated**: 2026-02-01  
**Maintained By**: Contributors  
**Questions?**: Open an issue or see AGENTS.md
